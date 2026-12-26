import csv
import gzip
import json
import re
import shutil
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from .model import clean
from .parts import PART_BYTES, split_file

def slug(s):
    return re.sub(r"[^a-z0-9]+","-",s.lower()).strip("-")

def attr(s):
    return clean(s,2048).replace('"',"'").replace("\\","/")

def spreadsheet(s):
    s=str(s)
    return "'"+s if s.startswith(("=","+","-","@","\t","\r")) else s

def compress(path):
    gz=path.with_suffix(path.suffix+".gz")
    with path.open("rb") as src, gz.open("wb") as target:
        with gzip.GzipFile(filename="",fileobj=target,mode="wb",mtime=0,compresslevel=6) as out:
            shutil.copyfileobj(src,out)
    return gz

def export_group(root,name,stations,group_mode="country",formats=("m3u","json","xml","csv","pls","xspf","m3u8"),part_bytes=PART_BYTES):
    root.mkdir(parents=True,exist_ok=True)
    split_files={}
    for fmt in formats:
        path=root/(name+"."+fmt)
        if fmt in ("m3u","m3u8"):
            with path.open("w",encoding="utf-8",newline="\n") as f:
                f.write("#EXTM3U\n")
                for st in stations:
                    group=st["country"] if group_mode=="country" else st["categories"][0]
                    f.write(f'#EXTINF:-1 tvg-name="{attr(st["name"])}" tvg-logo="{attr(st["logo"])}" group-title="{attr(group)}" tvg-country="{attr(st["country_code"])}",{attr(st["name"])}\n{st["url"]}\n')
        elif fmt=="json":
            path.write_text(json.dumps(stations,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
        elif fmt=="xml":
            node=ET.Element("stations",count=str(len(stations)))
            for st in stations:
                e=ET.SubElement(node,"station")
                for k,v in st.items():
                    child=ET.SubElement(e,k)
                    if isinstance(v,list):
                        for item in v: ET.SubElement(child,"item").text=str(item)
                    else: child.text=str(v)
            ET.ElementTree(node).write(path,encoding="utf-8",xml_declaration=True)
        elif fmt=="csv":
            keys=("name","url","country_code","country","categories","tags","sources","language","homepage","logo","codec","bitrate","source_id")
            with path.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f); w.writerow(keys)
                for st in stations:
                    w.writerow([spreadsheet("; ".join(st[k]) if isinstance(st.get(k),list) else st.get(k,"")) for k in keys])
        elif fmt=="pls":
            with path.open("w",encoding="utf-8",newline="\n") as f:
                f.write("[playlist]\n")
                for i,st in enumerate(stations,1):
                    f.write(f"File{i}={st['url']}\nTitle{i}={clean(st['name'])}\nLength{i}=-1\n")
                f.write(f"NumberOfEntries={len(stations)}\nVersion=2\n")
        elif fmt=="xspf":
            rootnode=ET.Element("playlist",{"version":"1","xmlns":"http://xspf.org/ns/0/"})
            tracklist=ET.SubElement(rootnode,"trackList")
            for st in stations:
                t=ET.SubElement(tracklist,"track")
                for k,v in (("location",st["url"]),("title",st["name"]),("image",st["logo"])):
                    if v: ET.SubElement(t,k).text=v
            ET.ElementTree(rootnode).write(path,encoding="utf-8",xml_declaration=True)
        # Compress the full original first; split each representation independently.
        gz=compress(path)
        for output in (path,gz):
            manifest=split_file(output,part_bytes)
            if manifest: split_files[output]=manifest
    return split_files

def exports(root,stations,part_bytes=PART_BYTES):
    split_files=export_group(root,"all",stations,part_bytes=part_bytes)
    # A separate M3U grouped by primary category, plus explicit lists for every category.
    split_files.update(export_group(root,"all-by-category",stations,"category",("m3u","m3u8"),part_bytes))
    by_country=defaultdict(list); by_cat=defaultdict(list); by_source=defaultdict(list)
    for st in stations:
        by_country[st["country_code"]].append(st)
        for cat in st["categories"]: by_cat[cat].append(st)
        for source in st["sources"]: by_source[source].append(st)
    index={"total":len(stations),"part_bytes":part_bytes,"countries":{},"categories":{},"sources":{}}
    for key,rows in sorted(by_country.items()):
        split_files.update(export_group(root/"countries",key.lower(),rows,part_bytes=part_bytes))
        index["countries"][key]={"name":rows[0]["country"],"count":len(rows),"path":"countries/"+key.lower()}
    for key,rows in sorted(by_cat.items()):
        name=slug(key); split_files.update(export_group(root/"categories",name,rows,part_bytes=part_bytes))
        index["categories"][key]={"count":len(rows),"path":"categories/"+name}
    for key,rows in sorted(by_source.items()):
        name=slug(key); split_files.update(export_group(root/"sources",name,rows,part_bytes=part_bytes))
        index["sources"][key]={"count":len(rows),"path":"sources/"+name}
    index["split_files"]={p.relative_to(root).as_posix(): m.relative_to(root).as_posix()
                          for p,m in sorted(split_files.items())}
    path=root/"index.json"; path.write_text(json.dumps(index,ensure_ascii=False,indent=2)+"\n")
    gz=compress(path)
    for output in (path,gz): split_file(output,part_bytes)
