import asyncio
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import sys
from .net import session,validate,safe_url,ProbeError
from .sources import radio_browser,TuneIn,DIRECTORY_ERRORS
from .model import clean,record,urlkey,normalized,same_station,merge,country_code
from .export import exports

def read(path,default):
    return json.loads(path.read_text()) if path.exists() else default

def issue_fields(body):
    sections={}
    for section in re.split(r"(?m)^###\s+",body or "")[1:]:
        title,_,value=section.partition("\n")
        sections[title.strip()]=value.strip()
    values={k:sections.get(k,"") for k in ("Station name","Stream URL","Country","Category / tags","Language","Official website")}
    for k,v in values.items():
        if "\n" in v or v=="_No response_": values[k]=""
    return values

def request_station(issue):
    f=issue_fields(issue.get("body"))
    if not f["Station name"] or not f["Stream URL"] or not f["Country"]:
        raise ProbeError("Please use the station request form and complete its required fields.")
    cc=country_code(f["Country"])
    if cc=="ZZ" and f["Country"].upper()!="ZZ":
        raise ProbeError("Provide a valid ISO 3166-1 alpha-2 country code or English country name.")
    safe_url(f["Stream URL"])
    return record(f["Station name"],f["Stream URL"],cc,f["Category / tags"],"Manual",
                  language=f["Language"],homepage=f["Official website"],source_id=str(issue["number"]))

def valid_publish_url(url):
    # Reject common private/authentication or expiring link parameters. Direct
    # public streams can legitimately contain benign query parameters.
    return not re.search(r"(?i)(?:[?&])(?:token|access_token|auth|authorization|signature|sig|x-amz-signature|x-amz-credential|key|password|expires|expire|expiry|hdnts|hdnea|jwt)=",url)

async def validate_many(s,records,time_budget=4200,cache=None):
    cache={} if cache is None else cache
    groups=defaultdict(list)
    for st in records:
        if st["name"] and valid_publish_url(st["url"]):
            groups[urlkey(st["url"])].append(st)
    work=asyncio.Queue()
    for key in groups:
        if key not in cache: work.put_nowait(key)
    async def worker():
        while not work.empty():
            try: key=work.get_nowait()
            except asyncio.QueueEmpty: break
            st=groups[key][0]
            result,error=await validate(s,st["url"])
            if result and not valid_publish_url(result): result=None
            cache[key]=result
            work.task_done()
    tasks=[asyncio.create_task(worker()) for _ in range(min(100,work.qsize()))]
    if tasks:
        done,pending=await asyncio.wait(tasks,timeout=time_budget)
        for t in pending: t.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
        for t in done:
            if not t.cancelled() and t.exception(): raise t.exception()
    ok=[]
    for key,rows in groups.items():
        if cache.get(key):
            for st in rows: ok.append(dict(st,url=cache[key]))
    return ok

def duplicate(st,providers):
    return any(same_station(st,p) for p in providers)

async def run(state,out,issues_path,results_path):
    previous=read(state/"providers.json",{})
    manual_old=read(state/"manual.json",[])
    issues=read(issues_path,[])
    out.mkdir(parents=True,exist_ok=True)
    tune_enabled=os.getenv("RADIODB_TUNEIN","true").lower()=="true"
    rb_ok=True; tune_ok=tune_enabled; complete=False
    async with session() as s:
        try: rb=await radio_browser(s)
        except DIRECTORY_ERRORS as e:
            print("Radio Browser unavailable; re-probing previous entries.",flush=True)
            rb=previous.get("radio_browser",[]); rb_ok=False
        tuning=TuneIn(s,limit=int(os.getenv("RADIODB_TUNEIN_BUDGET","600")))
        tune_prev=previous.get("tunein",[]) if tune_enabled else []
        crawl=previous.get("crawl",{}) if tune_enabled else {}
        new_tune=[]; hits=set()
        if tune_enabled:
            new_tune,crawl,hits,complete=await tuning.crawl(crawl)
            tune_ok=not tuning.blocked
            if complete:
                tune_prev=[x for x in tune_prev if x.get("source_id") in hits]
        tune_candidates=list({(x["source_id"],urlkey(x["url"])):x for x in tune_prev+new_tune}.values())
        print(f"Candidates: Radio Browser={len(rb)}, TuneIn={len(tune_candidates)}, manual={len(manual_old)}; validating.",flush=True)
        # Revalidate existing manual first and provider entries in a shared pass.
        cache={}
        live_manual=await validate_many(s,manual_old,time_budget=300,cache=cache)
        live_providers=await validate_many(s,rb+tune_candidates,time_budget=4200,cache=cache)
        results=[]
        for issue in issues[:25]:
            if not issue.get("title","").startswith("[Station]"): continue
            num=issue["number"]; status=None
            try:
                st=request_station(issue)
                if not valid_publish_url(st["url"]): raise ProbeError("Use a public non-expiring stream URL without access tokens.")
                if any(x["source_id"]==str(num) for x in live_manual):
                    status="Accepted: your previously validated station remains in RadioDB."
                elif duplicate(st,rb+tune_candidates+live_providers+live_manual):
                    status="Rejected: this station or stream is already known to Radio Browser, TuneIn or RadioDB."
                elif not rb_ok or not tune_ok:
                    # Do not falsely assert a station is absent from both catalogues.
                    continue
                else:
                    try:
                        names=await tuning.search(st["name"])
                    except DIRECTORY_ERRORS:
                        continue
                    if any(normalized(n)==normalized(st["name"]) for n in names):
                        status="Rejected: a station with this name is already listed in TuneIn."
                    else:
                        good,error=await validate(s,st["url"])
                        if good and valid_publish_url(good):
                            st["url"]=good
                            if duplicate(st,live_providers+live_manual):
                                status="Rejected: this stream is already indexed."
                            else:
                                live_manual.append(st)
                                status="Accepted: a public playable stream passed validation and was included in RadioDB."
                        else: status="Rejected: the supplied URL did not pass public audio validation ("+(error or "non-public or expiring stream")+"). Submit a new issue with a working public URL."
            except ProbeError as e:
                status="Rejected: "+str(e)
            if status: results.append({"number":num,"message":status,"updatedAt":issue.get("updatedAt")})
        # Remove duplicates as a manually submitted station later joins a source.
        live_manual=[x for x in live_manual if not duplicate(x,live_providers)]
        stations=merge(live_providers+live_manual)
        if not stations and (rb or tune_candidates or manual_old or not rb_ok):
            raise RuntimeError("No verified station; previous published snapshot left untouched.")
        if not stations: raise RuntimeError("Empty catalogue; publication aborted.")
        exports(out,stations)
        (out/"status.json").write_text(json.dumps({"radio_browser_available":rb_ok,"tunein_enabled":tune_enabled,
          "tunein_blocked":tuning.blocked,"tunein_cycle_completed":complete,"tunein_requests":tuning.count,
          "station_count":len(stations),"validation_unchecked":sum(1 for x in rb+tune_candidates if urlkey(x["url"]) not in cache)},indent=2)+"\n")
        (out/"README.md").write_text("# RadioDB generated data\n\nGenerated automatically. Do not edit this branch. See the [main branch](../main) for documentation.\n\nDownload all.m3u, all-by-category.m3u, or the country/category/source files. Formats have .gz copies. Internal snapshots are encrypted.\n")
        # Only live station data is retained. Queue/visited IDs are crawl metadata.
        (state/"manual.json").write_text(json.dumps(live_manual,ensure_ascii=False))
        (state/"providers.json").write_text(json.dumps({"radio_browser":[x for x in live_providers if x["source"]=="Radio Browser"],"tunein":[x for x in live_providers if x["source"]=="TuneIn"],"crawl":crawl},ensure_ascii=False))
        results_path.write_text(json.dumps(results))
        print(f"Validated {len(stations)} unique stream URLs.",flush=True)

if __name__=="__main__":
    asyncio.run(run(*(Path(x) for x in sys.argv[1:])))
