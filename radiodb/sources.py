"""Radio Browser and rate-limited TuneIn OPML discovery."""
import asyncio
from collections import deque
import json
import re
import time
from urllib.parse import urljoin,urlsplit,urlunsplit,urlencode,parse_qsl
import xml.etree.ElementTree as ET
import aiohttp
from .model import record,country_code,normalized
from .net import request,read_bounded,ProbeError,safe_url,playlist_links,valid_publish_url

RB_URL="https://all.api.radio-browser.info/json/stations?limit=999999999"
TUNE_ROOT="https://opml.radiotime.com/Browse.ashx?id=r0&format=all"
TUNE_CRAWL_SCHEMA=2
TUNE_HOSTS={"opml.radiotime.com"}
DIRECTORY_ERRORS=(ProbeError,aiohttp.ClientError,asyncio.TimeoutError,OSError,ValueError,ET.ParseError)
def xml_document(data):
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)",data,re.I):
        raise ProbeError("XML declarations are not allowed")
    return ET.fromstring(data)

async def radio_browser(s):
    allowed={"all.api.radio-browser.info","de1.api.radio-browser.info","fi1.api.radio-browser.info","nl1.api.radio-browser.info"}
    r=await request(s,RB_URL,allowed=allowed,timeout=aiohttp.ClientTimeout(total=150,connect=15,sock_read=45))
    async with r:
        raw=json.loads(await read_bounded(r,256_000_000))
    if not isinstance(raw,list) or not raw:
        raise ProbeError("Empty or malformed Radio Browser catalogue")
    rows=[]
    for a in raw:
        if not isinstance(a,dict): continue
        url=a.get("url_resolved") or a.get("url")
        try: safe_url(url)
        except ProbeError: continue
        if not a.get("name"): continue
        row=record(a["name"], url, a.get("countrycode") or a.get("country"),a.get("tags"),"Radio Browser",
                           language=a.get("language"),homepage=a.get("homepage"),logo=a.get("favicon"),
                           bitrate=a.get("bitrate"),codec=a.get("codec"),source_id=a.get("stationuuid"))
        original=a.get("url")
        try:
            safe_url(original)
            if valid_publish_url(original): row["aliases"]=[original]
        except ProbeError: pass
        rows.append(row)
    if not rows:
        raise ProbeError("No usable Radio Browser metadata")
    return rows

def tune_url(url):
    if not url: return None
    try:
        p=urlsplit(urljoin(TUNE_ROOT,url))
        if p.hostname not in TUNE_HOSTS or p.username or p.password or p.port not in (None,80,443):
            return None
        # Keep all other OPML parameters, including the plural formats parameter.
        query=[(key,value) for key,value in parse_qsl(p.query,keep_blank_values=True) if key.casefold()!="format"]
        query.append(("format","all"))
        return urlunsplit(("https",p.hostname,p.path,urlencode(query),""))
    except ValueError:
        return None

class TuneIn:
    def __init__(self,s,limit=600,interval=1.0):
        self.s=s; self.limit=limit; self.interval=interval; self.count=0; self.last=0; self.blocked=False

    async def get(self,url):
        if self.blocked or self.count>=self.limit:
            raise ProbeError("TuneIn request budget exhausted")
        url=tune_url(url)
        if not url: raise ProbeError("Not a TuneIn directory URL")
        await asyncio.sleep(max(0,self.interval-(time.monotonic()-self.last)))
        self.last=time.monotonic(); self.count+=1
        try:
            r=await request(self.s,url,allowed=TUNE_HOSTS,normalize_url=tune_url)
            async with r: return await read_bounded(r,4_000_000)
        except ProbeError as e:
            if str(e) in ("HTTP 401","HTTP 403","HTTP 429"):
                self.blocked=True
            raise

    async def browse(self,job):
        root=xml_document(await self.get(job["url"]))
        status=root.findtext("./head/status")
        if status and status.strip()!="200":
            if status.strip() in {"401","403","429"}: self.blocked=True
            raise ProbeError("TuneIn directory status "+status.strip()[:3])
        jobs=[]
        def walk(node,cc,tags):
            for item in node.findall("outline"):
                a=item.attrib; title=a.get("text",""); guide=a.get("guide_id","")
                nextcc=country_code(title)
                if nextcc=="ZZ": nextcc=cc
                nt=(tags+" "+title)[:1000]
                url=tune_url(a.get("URL") or a.get("url") or "")
                typ=a.get("type","").lower()
                if typ=="link" and url and "browse.ashx" in url.lower():
                    # Only geography, radio categories and pagination; not shows/podcasts.
                    if guide.startswith(("p","t","a")) or a.get("key") in {"podcast","podcasts","audiobooks"}:
                        continue
                    jobs.append({"kind":"browse","url":url,"cc":nextcc,"tags":nt})
                elif typ=="audio" and (guide.startswith("s") or a.get("item")=="station"):
                    if url and "tune.ashx" in url.lower():
                        jobs.append({"kind":"station","url":url,"cc":cc,"tags":tags,
                                     "name":title,"id":guide,"logo":a.get("image",""),"bitrate":a.get("bitrate",""),"codec":a.get("formats","")})
                walk(item,nextcc,nt)
        body=root.find("body")
        if body is not None: walk(body,job.get("cc","ZZ"),job.get("tags",""))
        return jobs

    async def resolve(self,job):
        # The OPML endpoint normally returns a plain list of streams; no
        # authentication, proprietary credentials or alternate routes are used.
        data=await self.get(job["url"])
        if data.lstrip().startswith(b"<"):
            root=xml_document(data)
            urls=[a.get("URL") or a.get("url") for a in (x.attrib for x in root.iter("outline")) if a.get("type")=="audio"]
        elif data.lstrip().startswith((b"{",b"[")) and not data.lstrip().startswith(b"[playlist]"):
            obj=json.loads(data); obj=obj.get("body",[]) if isinstance(obj,dict) else obj
            urls=[x.get("url") or x.get("URL") for x in obj if isinstance(x,dict)]
        else:
            urls=playlist_links(data,job["url"])
        rows=[]
        for url in list(dict.fromkeys(x for x in urls if x))[:5]:
            try: safe_url(url)
            except ProbeError: continue
            if tune_url(url): continue
            rows.append(record(job["name"],url,job.get("cc"),job.get("tags"),"TuneIn",
                               logo=job.get("logo"),bitrate=job.get("bitrate"),codec=job.get("codec"),source_id=job.get("id")))
        return rows

    async def crawl(self,state):
        """Resume bounded discovery; old valid entries are re-probed by caller."""
        initial={"kind":"browse","url":TUNE_ROOT,"cc":"ZZ","tags":""}
        # A previous crawl without format=all must restart discovery; validated
        # stations from the previous snapshot remain available to the caller.
        if state.get("schema")!=TUNE_CRAWL_SCHEMA: state={}
        queue=deque(state.get("queue") or [initial])
        seen=set(state.get("seen",[])); hits=set(state.get("hits",[]))
        candidates=[]
        while queue and self.count<self.limit-30 and not self.blocked:
            job=queue.popleft()
            key=job["kind"]+":"+job["url"]
            if key in seen: continue
            try:
                if job["kind"]=="browse":
                    children=await self.browse(job)
                    for child in children:
                        if child["kind"]=="station": queue.appendleft(child)
                        else: queue.append(child)
                else:
                    rows=await self.resolve(job)
                    candidates.extend(rows)
                    if job.get("id") and rows: hits.add(job["id"])
                seen.add(key)
            except DIRECTORY_ERRORS:
                # A temporary problem must not mark the directory job complete.
                queue.append(job)
                break
        complete=not queue
        next_state={} if complete else {"schema":TUNE_CRAWL_SCHEMA,"queue":list(queue),"seen":sorted(seen),"hits":sorted(hits)}
        return candidates,next_state,hits,complete

    async def search(self,name):
        url="https://opml.radiotime.com/Search.ashx?"+urlencode({"query":name})
        root=xml_document(await self.get(url))
        status=root.findtext("./head/status")
        if status and status.strip()!="200":
            raise ProbeError("TuneIn search unavailable")
        return [x.attrib.get("text","") for x in root.iter("outline")
                if x.attrib.get("type")=="audio" and (x.attrib.get("guide_id","").startswith("s") or x.attrib.get("item")=="station")]
