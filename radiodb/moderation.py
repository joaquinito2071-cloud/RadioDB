"""Issue classification and encrypted catalogue exclusion policy."""
import re
from datetime import datetime, timezone
from .model import clean, normalized, country_code, record, urlkey
from .net import ProbeError, safe_url, valid_publish_url

STATION_PREFIX="[station]"
RECOVERY_PREFIX="[recovery]"
RECOVERY_CONFIRM="I request restoration of this exact previously removed station and understand that protected removals need owner approval."
REMOVAL_PREFIXES=("[removal]","[dmca]","[takedown]")
STATION_CONFIRM="This is a publicly accessible, authorized radio stream without credentials."
REMOVAL_CONFIRM="I am the rights holder, authorized representative, or have a legitimate reason to request this removal."
REASONS={"Copyright / DMCA","Broadcaster or rights holder request","Privacy or safety","Other legitimate reason"}
SCOPES={"Specific stream URL","Entire station"}

def sections(body):
    values={}
    for section in re.split(r"(?m)^###\s+",body or "")[1:]:
        title,_,value=section.partition("\n")
        values[title.strip()]=value.strip()
    return values

def single(values,key):
    s=values.get(key,"").strip()
    return s if s and "\n" not in s and s!="_No response_" else ""

def checked(values,phrase):
    return any(line.strip().casefold()==("- [x] "+phrase).casefold() for line in values.get("Confirmation","").splitlines())

def issue_kind(issue):
    title=issue.get("title","").casefold()
    if title.startswith(STATION_PREFIX): return "station"
    if title.startswith(RECOVERY_PREFIX): return "recovery"
    if title.startswith(REMOVAL_PREFIXES): return "removal"
    return "unsupported"

def common(values):
    name=clean(single(values,"Station name"))
    url=single(values,"Stream URL")
    country=single(values,"Country")
    if not name or not url or not country:
        raise ProbeError("Use the appropriate issue form and complete its required fields.")
    cc=country_code(country)
    if cc=="ZZ" and country.upper()!="ZZ":
        raise ProbeError("Provide a valid ISO 3166-1 alpha-2 country code or English country name.")
    safe_url(url)
    if not valid_publish_url(url):
        raise ProbeError("Provide a public, non-expiring URL without credentials or access tokens.")
    return name,url,cc

def request_station(issue):
    f=sections(issue.get("body"))
    name,url,cc=common(f)
    if not checked(f,STATION_CONFIRM):
        raise ProbeError("Confirm that the submitted stream is publicly accessible and authorized.")
    return record(name,url,cc,single(f,"Category / tags"),"Manual",
                  language=single(f,"Language"),homepage=single(f,"Official website"),source_id=str(issue["number"]))

def request_removal(issue):
    f=sections(issue.get("body"))
    name,url,cc=common(f)
    reason=single(f,"Removal reason")
    scope=single(f,"Removal scope")
    details=clean(single(f,"Public explanation"),1000)
    if reason not in REASONS or scope not in SCOPES or not details or not checked(f,REMOVAL_CONFIRM):
        raise ProbeError("Complete the removal form, select a reason and scope, and confirm the declaration.")
    if scope=="Entire station" and cc=="ZZ":
        raise ProbeError("An entire-station removal requires a known country.")
    # Do not retain free-text explanations, claimants' details, or evidence.
    return {"issue_number":int(issue["number"]),"station_name":name,"country_code":cc,
            "url":urlkey(url),"reason":reason,"scope":scope,
            "issue_created_at":issue.get("createdAt") or issue.get("created_at"),
            "requester_id":issue.get("requester_id")}

def request_recovery(issue):
    f=sections(issue.get("body"))
    name,url,cc=common(f)
    original=single(f,"Original removal issue").lstrip("#")
    if (not re.fullmatch(r"[1-9][0-9]{0,12}", original)
            or not single(f,"Public explanation") or not checked(f,RECOVERY_CONFIRM)):
        raise ProbeError("Complete the recovery form with the original removal issue number and declaration.")
    return {"issue_number":int(issue["number"]), "original_issue":int(original),
            "station_name":name, "country_code":cc, "url":urlkey(url),
            "requester_id":issue.get("requester_id"), "approved":issue.get("recovery_approved") is True}

def classify(issue):
    kind=issue_kind(issue)
    try:
        if kind=="station": return kind,request_station(issue),None
        if kind=="removal": return kind,request_removal(issue),None
        if kind=="recovery": return kind,request_recovery(issue),None
        return kind,None,"Rejected: RadioDB accepts only manual station, catalogue removal and recovery requests. Use the issue forms."
    except (ProbeError,ValueError) as e:
        return kind,None,"Rejected: "+str(e)

def response(issue,message):
    return {"number":int(issue["number"]),"message":message,"updatedAt":issue.get("updatedAt") or issue.get("updated_at")}

def station_urls(st):
    return {urlkey(u) for u in [st["url"],*st.get("aliases",[])] if isinstance(u,str) and u}

def identity(st):
    return (normalized(st["name"]),st["country_code"])

def source_key(st):
    return (st.get("source",""),st.get("source_id",""))

class Blacklist:
    def __init__(self,entries):
        if not isinstance(entries,list): raise ValueError("Invalid blacklist")
        self.entries=entries
        self.refresh()

    def refresh(self):
        self.urls=set(); self.identities=set(); self.ids=set(); self.issues=set()
        for e in self.entries:
            self.issues.add(e["issue_number"])
            if e.get("restored_at"): continue
            self.urls.update([e["url"],*e.get("aliases",[])])
            if e.get("station_identity"): self.identities.add(tuple(e["station_identity"]))
            self.ids.update(tuple(x) for x in e.get("source_ids",[]))

    def has_url(self,url):
        return urlkey(url) in self.urls

    def matches(self,st):
        return bool(station_urls(st)&self.urls or identity(st) in self.identities or source_key(st) in self.ids)

    def filter(self,rows):
        return [st for st in rows if not self.matches(st)]

    def learn_blocked_aliases(self,rows):
        # If a blocked URL is also listed under an already-known alias, retain
        # only that station's alternate endpoint spellings, not unrelated URLs.
        index={}
        for i,e in enumerate(self.entries):
            if e.get("restored_at"): continue
            for url in {e["url"],*e.get("aliases",[])}:
                index.setdefault(url,set()).add(i)
        for st in rows:
            aliases=station_urls(st)
            affected=set().union(*(index.get(url,set()) for url in aliases))
            for i in affected:
                e=self.entries[i]
                e["aliases"]=sorted(({e["url"],*e.get("aliases",[])}|aliases)-{e["url"]})
                for url in aliases: index.setdefault(url,set()).add(i)
        self.refresh()

    def apply(self,request,rows):
        if request["issue_number"] in self.issues:
            return "Accepted: this removal request was already recorded in the encrypted blacklist."
        e=dict(request, recorded_at=datetime.now(timezone.utc).isoformat())
        anchors=[s for s in rows if e["url"] in station_urls(s)]
        matching=[s for s in anchors if identity(s)==(normalized(e["station_name"]),e["country_code"])]
        targets=anchors
        if e["scope"]=="Entire station" and matching:
            key=identity(matching[0])
            e["station_identity"]=list(key)
            targets=[s for s in rows if identity(s)==key or source_key(s) in {source_key(m) for m in matching if m.get("source_id")}]
            e["source_ids"]=[list(k) for k in sorted({source_key(s) for s in targets if s.get("source_id")})]
            note="The matching station and its known alternate streams are excluded."
        elif e["scope"]=="Entire station":
            note="The exact URL is excluded; no matching name/country/URL was available to safely block the entire station."
        else:
            note="The exact URL and known redirects/aliases are excluded."
        e["aliases"]=sorted(set().union(*(station_urls(s) for s in targets))-{e["url"]})
        e["matched_candidates"]=len(targets)
        e["restorable_manual"]=[dict(st) for st in targets if st.get("source")=="Manual"]
        self.entries.append(e); self.refresh()
        return "Accepted: the catalogue removal has been recorded. "+note+" This is an administrative delisting, not a legal determination."

def process_removals(issues,blacklist,rows):
    results=[]
    for issue in issues:
        kind,request,error=classify(issue)
        if error: results.append(response(issue,error))
        elif kind=="removal": results.append(response(issue,blacklist.apply(request,rows)))
    return results
