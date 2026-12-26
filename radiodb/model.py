import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

COUNTRIES=json.loads(Path(__file__).with_name("countries.json").read_text())
CATEGORIES={
 "Pop":("pop","top 40","top40","hits","adult contemporary","chanson","schlager"),
 "Rock":("rock","metal","punk","alternative","indie"),
 "Electronic":("electronic","dance","house","techno","edm","trance","dubstep"),
 "Jazz & Blues":("jazz","blues","swing","soul"),
 "Classical":("classical","classic music","opera","symphony","clásica","classique"),
 "News":("news","noticias","actualités","nachrichten","notizie","informação"),
 "Talk":("talk","speech","interview","discussion","debate"),
 "Sports":("sport","deporte","football","soccer"),
 "Children & Family":("children","kids","family","infantil","niños","enfants","bambini","crianças","miliki","cantajuego"),
 "Religious":("religious","christian","gospel","catholic","islam","religión","worship"),
 "Country & Folk":("country","folk","bluegrass","traditional","folklore"),
 "Latin":("latin","reggaeton","salsa","bachata","merengue","cumbia","regional mexicano"),
 "Hip Hop & R&B":("hip hop","hip-hop","rap","r&b","urban"),
 "Oldies":("oldies","retro","nostalgia","60s","70s","80s","90s"),
 "World":("world","international","african","bollywood","arabic","k-pop","j-pop"),
 "Community":("community","local","college","university","public radio"),
 "Ambient & Chill":("ambient","chill","lofi","relax","easy listening"),
}
def clean(s, length=500):
    return " ".join("".join(c if c.isprintable() else " " for c in str(s or "")).split())[:length]

def normalized(s):
    return " ".join(re.sub(r"[^a-z0-9]+"," ",unicodedata.normalize("NFKD",clean(s)).encode("ascii","ignore").decode().lower()).split())

COUNTRY_ALIASES={normalized(n):c for c,n in COUNTRIES.items()}
COUNTRY_ALIASES.update({"usa":"US","uk":"GB","united states of america":"US","españa":"ES","espana":"ES","great britain":"GB","czech republic":"CZ","russian federation":"RU","republic of korea":"KR","brasil":"BR"})
def country_code(value):
    v=clean(value)
    return v.upper() if v.upper() in COUNTRIES else COUNTRY_ALIASES.get(normalized(v),"ZZ")

def categories(tags):
    text=normalized(tags)
    found=[k for k,words in CATEGORIES.items() if any(re.search(r"(?<!\w)"+re.escape(normalized(w))+r"(?!\w)",text) for w in words)]
    return found or ["Other"]

def urlkey(url):
    try:
        u=urlsplit(url)
        host=(u.hostname or "").lower().rstrip(".")
        if ":" in host: host=f"[{host}]"
        port=u.port
        return urlunsplit((u.scheme.lower(),host+(f":{port}" if port and port!={"http":80,"https":443}.get(u.scheme) else ""),u.path or "/",u.query,""))
    except ValueError:
        return url

def record(name,url,cc="ZZ",tags="",source="",**kw):
    cc=country_code(cc)
    name=clean(name)
    return {"name":name,"url":url,"country_code":cc,"country":COUNTRIES[cc],
            "categories":categories(tags),"tags":clean(tags,1000),"source":source,
            "language":clean(kw.get("language")),"homepage":clean(kw.get("homepage"),2048),
            "logo":clean(kw.get("logo"),2048),"codec":clean(kw.get("codec"),30),
            "bitrate":clean(kw.get("bitrate"),16),"source_id":clean(kw.get("source_id"),100)}

def same_station(a,b):
    if urlkey(a["url"])==urlkey(b["url"]):
        return True
    return normalized(a["name"])==normalized(b["name"]) and (a["country_code"]==b["country_code"] or "ZZ" in {a["country_code"],b["country_code"]})

def merge(stations):
    result={}
    rank={"Radio Browser":0,"TuneIn":1,"Manual":2}
    for st in sorted(stations,key=lambda x:rank.get(x["source"],9)):
        key=urlkey(st["url"])
        if key not in result:
            result[key]=dict({k:v for k,v in st.items() if k!="aliases"},sources=[st["source"]])
        else:
            old=result[key]
            old["sources"]=sorted(set(old["sources"]+[st["source"]]))
            old["categories"]=sorted(set(old["categories"]+st["categories"])-{"Other"}) or ["Other"]
            if old["country_code"]=="ZZ" and st["country_code"]!="ZZ":
                old["country_code"],old["country"]=st["country_code"],st["country"]
            for field in ("language","homepage","logo","codec","bitrate"):
                old[field]=old[field] or st[field]
    return sorted(result.values(),key=lambda x:(x["country"],x["name"].casefold(),x["url"]))
