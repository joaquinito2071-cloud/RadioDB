import asyncio
from collections import defaultdict
import json
import os
from pathlib import Path
import sys
from .net import session,validate,valid_publish_url,ProbeError
from .sources import radio_browser,TuneIn,DIRECTORY_ERRORS
from .model import urlkey,normalized,same_station,merge
from .moderation import Blacklist, classify, process_removals, response, request_station
from .export import exports
from .recovery import process_recoveries
from .parts import split_file, manifest_path

def read(path,default):
    return json.loads(path.read_text()) if path.exists() else default

async def validate_many(s,records,time_budget=4200,cache=None,blacklist=None):
    cache={} if cache is None else cache
    blacklist=Blacklist([]) if blacklist is None else blacklist
    groups=defaultdict(list)
    for st in blacklist.filter(records):
        if st["name"] and valid_publish_url(st["url"]):
            groups[urlkey(st["url"])].append(st)
    work=asyncio.Queue()
    for key in groups:
        if key not in cache: work.put_nowait(key)
    async def worker():
        while not work.empty():
            try: key=work.get_nowait()
            except asyncio.QueueEmpty: break
            st=groups[key][0]; trace=[]
            result,error=await validate(s,st["url"],blacklist.has_url,trace)
            if result and not valid_publish_url(result): result=None
            cache[key]=(result,[u for u in trace if valid_publish_url(u)])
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
        result,trace=cache.get(key,(None,[]))
        if result:
            for st in rows:
                aliases=sorted({st["url"],*st.get("aliases",[]),*trace}-{result})
                validated=dict(st,url=result,aliases=aliases)
                if not blacklist.matches(validated): ok.append(validated)
    return ok

def duplicate(st,providers):
    return any(same_station(st,p) for p in providers)

def snapshot(state,out,live_manual,live_providers,crawl,blacklist,status,results,results_path):
    live_manual=blacklist.filter(live_manual)
    live_providers=blacklist.filter(live_providers)
    stations=merge(live_providers+live_manual)
    exports(out,stations)
    (out/"status.json").write_text(json.dumps(dict(status,station_count=len(stations)),indent=2)+"\n")
    split_file(out/"status.json")
    (out/"README.md").write_text("# RadioDB generated data\n\nGenerated automatically. Do not edit this branch. See the [main branch](../main) for documentation.\n\nDownload all.m3u, all-by-category.m3u, or country/category/source files. Formats have .gz copies. Files over 100 MB are split into numbered parts; see the matching .manifest.json to reconstruct them. Internal snapshots are encrypted.\n")
    (state/"manual.json").write_text(json.dumps(live_manual,ensure_ascii=False))
    (state/"providers.json").write_text(json.dumps({"radio_browser":[x for x in live_providers if x["source"]=="Radio Browser"],"tunein":[x for x in live_providers if x["source"]=="TuneIn"],"crawl":crawl},ensure_ascii=False))
    (state/"blacklist.json").write_text(json.dumps(blacklist.entries,ensure_ascii=False))
    results_path.write_text(json.dumps(results))
    if not (out/"index.json").is_file() and not manifest_path(out/"index.json").is_file():
        raise RuntimeError("Missing catalogue index or split manifest")
    print(f"Snapshot contains {len(stations)} unique stream URLs.",flush=True)

async def run(state,out,issues_path,results_path):
    previous=read(state/"providers.json",{})
    manual_old=read(state/"manual.json",[])
    provider_old=previous.get("radio_browser",[])+previous.get("tunein",[])
    old=provider_old+manual_old
    issues=read(issues_path,[])
    blacklist=Blacklist(read(state/"blacklist.json",[]))
    old_count=len(blacklist.entries)
    out.mkdir(parents=True,exist_ok=True)
    if os.getenv("RADIODB_REMOVE_ONLY","false").lower()=="true":
        results=process_removals(issues,blacklist,old)
        if len(blacklist.entries)==old_count:
            results_path.write_text(json.dumps(results))
            return
        blacklist.learn_blocked_aliases(old)
        # Administrative delisting never introduces or revalidates stations.
        snapshot(state,out,manual_old,provider_old,previous.get("crawl",{}),blacklist,
                 {"update_type":"removal-only","streams_revalidated":False},results,results_path)
        return
    tune_enabled=os.getenv("RADIODB_TUNEIN","true").lower()=="true"
    rb_ok=True; tune_ok=tune_enabled; complete=False
    async with session() as s:
        try: rb=await radio_browser(s)
        except DIRECTORY_ERRORS:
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
        # Preserve known URL aliases from previous successful probes.
        known={(x["source"],urlkey(x["url"])):x for x in old}
        for st in rb+tune_candidates:
            former=known.get((st["source"],urlkey(st["url"])))
            if former:
                st["aliases"]=sorted(set(st.get("aliases",[])+former.get("aliases",[])))
        all_candidates=old+rb+tune_candidates
        results=process_removals(issues,blacklist,all_candidates)
        blacklist.learn_blocked_aliases(all_candidates)
        source_catalogue=rb+tune_candidates
        recovery_results, recovered = await process_recoveries(
            s, issues, blacklist, manual_old, source_catalogue, tuning, rb_ok and tune_ok)
        results.extend(recovery_results)
        rb=blacklist.filter(rb); tune_candidates=blacklist.filter(tune_candidates)
        print(f"Candidates after blacklist: Radio Browser={len(rb)}, TuneIn={len(tune_candidates)}, manual={len(manual_old)}.",flush=True)
        cache={}
        live_manual=await validate_many(s,manual_old,time_budget=300,cache=cache,blacklist=blacklist)
        live_providers=await validate_many(s,rb+tune_candidates,time_budget=4200,cache=cache,blacklist=blacklist)
        manual_issues=0
        for issue in issues:
            kind,st,error=classify(issue)
            if kind!="station" or error: continue
            if manual_issues>=25: break
            manual_issues+=1; num=issue["number"]; status=None
            if blacklist.matches(st):
                status="Rejected: this station or stream is on the removal blacklist."
            elif any(x["source_id"]==str(num) for x in live_manual):
                status="Accepted: your previously validated station remains in RadioDB."
            elif duplicate(st,source_catalogue+live_providers+live_manual):
                status="Rejected: this station or stream is already known to Radio Browser, TuneIn or RadioDB."
            elif not rb_ok or not tune_ok:
                continue
            else:
                try: names=await tuning.search(st["name"])
                except DIRECTORY_ERRORS: continue
                if any(normalized(n)==normalized(st["name"]) for n in names):
                    status="Rejected: a station with this name is already listed in TuneIn."
                else:
                    trace=[]
                    good,error=await validate(s,st["url"],blacklist.has_url,trace)
                    if good and valid_publish_url(good):
                        st["aliases"]=sorted({st["url"],*(x for x in trace if valid_publish_url(x))}-{good})
                        st["url"]=good
                        if blacklist.matches(st):
                            status="Rejected: this station or stream is on the removal blacklist."
                        elif duplicate(st,live_providers+live_manual):
                            status="Rejected: this stream is already indexed."
                        else:
                            live_manual.append(st)
                            status="Accepted: a public playable stream passed validation and was included in RadioDB."
                    else:
                        status="Rejected: the supplied URL did not pass public audio validation ("+(error or "non-public or expiring stream")+"). Submit a new issue with a working public URL."
            if status: results.append(response(issue,status))
        live_manual=[x for x in live_manual if not duplicate(x,live_providers)]
        if not live_providers and not live_manual and len(blacklist.entries)==old_count and not recovered:
            raise RuntimeError("No verified station; previous published snapshot left untouched.")
        snapshot(state,out,live_manual,live_providers,crawl,blacklist,
                 {"update_type":"full","streams_revalidated":True,"radio_browser_available":rb_ok,"tunein_enabled":tune_enabled,
                  "tunein_blocked":tuning.blocked,"tunein_cycle_completed":complete,"tunein_requests":tuning.count,
                  "validation_unchecked":sum(1 for x in rb+tune_candidates if urlkey(x["url"]) not in cache)},results,results_path)

if __name__=="__main__":
    asyncio.run(run(*(Path(x) for x in sys.argv[1:])))
