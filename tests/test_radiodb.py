import asyncio
import gzip
import json
import os
from pathlib import Path
import tempfile
import subprocess
import sys
import textwrap
import unittest
from unittest.mock import patch,AsyncMock
import xml.etree.ElementTree as ET
from radiodb.model import record,merge,categories,country_code,same_station
from radiodb.net import safe_url, public_ip,looks_audio,playlist_links,ProbeError
from radiodb.sources import tune_url,xml_document,TuneIn,TUNE_ROOT
from radiodb.archive import seal,unseal,main as archive_main
from radiodb.export import exports
from radiodb.parts import PART_BYTES, split_file, join_parts, manifest_path, check_tree
from radiodb.run import request_station,valid_publish_url,validate_many,run
from radiodb.net import request
from radiodb.close_issue import finish_issue,lock_issue
from radiodb.moderation import Blacklist,classify,request_removal,STATION_CONFIRM,REMOVAL_CONFIRM

class Tests(unittest.TestCase):
    def test_security(self):
        for url in ["file:///etc/passwd","http://127.0.0.1/a","http://169.254.169.254/","http://[::1]/","http://[::ffff:127.0.0.1]/","http://localhost/","http://user:pass@example.com/","https://example.com/a\n#EXTINF"]:
            with self.subTest(url=url),self.assertRaises(ProbeError): safe_url(url)
        self.assertTrue(public_ip("8.8.8.8"))
        self.assertFalse(public_ip("100.64.0.1"))
        self.assertFalse(valid_publish_url("https://example.com/audio?token=abc"))
        self.assertEqual(safe_url("https://example.com:8000/live"),"https://example.com:8000/live")
    def test_audio_and_playlists(self):
        self.assertFalse(looks_audio(b"<html>Forbidden</html>","audio/mpeg"))
        self.assertFalse(looks_audio(b"Please subscribe to continue","audio/mpeg"))
        self.assertTrue(looks_audio(b"ID3"+b"\x00"*20,"application/octet-stream"))
        self.assertEqual(playlist_links(b"[playlist]\nFile1=https://example.com/a\n","https://example.org"),["https://example.com/a"])
        self.assertEqual(playlist_links(b"#EXTM3U\nchunk.aac\n","https://example.org/live/index.m3u8"),["https://example.org/live/chunk.aac"])
    def test_country_and_category(self):
        self.assertEqual(country_code("Spain"),"ES")
        self.assertIn("Children & Family",categories("infantil, children"))
        a=record("Radio Example","https://example.com", "ES","kids","Radio Browser")
        b=record("RADIO EXAMPLE","https://example.com/", "ES","news","TuneIn")
        self.assertTrue(same_station(a,b))
        merged=merge([a,b])
        self.assertEqual(len(merged),1)
        self.assertEqual(len(merged[0]["sources"]),2)
    def test_issue_form(self):
        issue={"number":22,"body":"### Station name\n\nExample\n\n### Stream URL\n\nhttps://example.com/live\n\n### Country\n\nES\n\n### Category / tags\n\nKids\n\n### Confirmation\n\n- [x] "+STATION_CONFIRM}
        self.assertEqual(request_station(issue)["country"],"Spain")
        with self.assertRaises(ProbeError): request_station({"number":1,"body":"anything"})
    def test_directory(self):
        self.assertEqual(tune_url("http://opml.radiotime.com/Browse.ashx?id=r0"),"https://opml.radiotime.com/Browse.ashx?id=r0&format=all")
        self.assertIsNone(tune_url("https://example.com"))
        self.assertEqual(tune_url("https://opml.radiotime.com/Tune.ashx?id=s123&format=mp3&FORMAT=aac&formats=mp3%2Caac&empty="),"https://opml.radiotime.com/Tune.ashx?id=s123&formats=mp3%2Caac&empty=&format=all")
        self.assertEqual(tune_url("https://opml.radiotime.com/Search.ashx?query=Radio+Example"),"https://opml.radiotime.com/Search.ashx?query=Radio+Example&format=all")
        self.assertEqual(tune_url(TUNE_ROOT),TUNE_ROOT)
        with self.assertRaises(ProbeError): xml_document(b'<!DOCTYPE x [<!ENTITY x "a">]><x/>')
        sample=b'<opml><head><status>200</status></head><body><outline type="link" text="Spain" URL="http://opml.radiotime.com/Browse.ashx?id=r1"/><outline type="audio" text="Example" guide_id="s1" URL="http://opml.radiotime.com/Tune.ashx?id=s1"/></body></opml>'
        t=TuneIn(None)
        t.get=AsyncMock(return_value=sample)
        jobs=asyncio.run(t.browse({"url":"https://opml.radiotime.com/Browse.ashx?id=r0","cc":"ZZ"}))
        self.assertEqual(jobs[0]["cc"],"ES")
        self.assertEqual(jobs[1]["kind"],"station")
        self.assertTrue(all(x["url"].endswith("&format=all") for x in jobs))
    def test_tunein_format_all_redirect_and_checkpoint(self):
        from types import SimpleNamespace
        first=SimpleNamespace(status=302,headers={"Location":"/Browse.ashx?id=r9&format=mp3"},close=lambda:None)
        final=SimpleNamespace(status=200,headers={},close=lambda:None)
        session=SimpleNamespace(get=AsyncMock(side_effect=[first,final]))
        result=asyncio.run(request(session,TUNE_ROOT,allowed={"opml.radiotime.com"},normalize_url=tune_url))
        self.assertEqual(result.status,200)
        self.assertEqual(session.get.await_args_list[1].args[0],"https://opml.radiotime.com/Browse.ashx?id=r9&format=all")
        t=TuneIn(None,limit=31)
        async def browse(job):
            self.assertEqual(job["url"],TUNE_ROOT)
            t.count+=1
            return [{"kind":"browse","url":tune_url("/Browse.ashx?id=r9"),"cc":"ZZ","tags":""}]
        t.browse=browse
        _,checkpoint,_,complete=asyncio.run(t.crawl({"queue":[{"kind":"browse","url":"https://opml.radiotime.com/Browse.ashx?id=old","cc":"ZZ"}]}))
        self.assertFalse(complete)
        self.assertEqual(checkpoint["schema"],2)
        self.assertTrue(checkpoint["queue"][0]["url"].endswith("format=all"))
    def test_invalid_not_published(self):
        a=record("Good","https://example.com/live","ES","pop","Radio Browser")
        b=record("Bad","https://example.org/live","ES","pop","Radio Browser")
        async def mock(_,url,blocked=None,trace=None): return (url,None) if "example.com" in url else (None,"HTTP 403")
        with patch("radiodb.run.validate",side_effect=mock):
            result=asyncio.run(validate_many(None,[a,b]))
        self.assertEqual([x["name"] for x in result],["Good"])
    def test_formats(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            exports(root,merge([record('Name & "Quote"',"https://example.com/a?x=1&y=2","ES","kids","Manual")]))
            for ext in ["m3u","m3u8","json","xml","csv","pls","xspf"]:
                p=root/("all."+ext)
                self.assertEqual(p.read_bytes(),gzip.decompress((root/(p.name+".gz")).read_bytes()))
            self.assertEqual(json.loads((root/"all.json").read_text())[0]["country"],"Spain")
            ET.parse(root/"all.xml"); ET.parse(root/"all.xspf")
            self.assertTrue((root/"categories/children-family.m3u").exists())
            self.assertTrue((root/"countries/es.m3u").exists())
    def test_file_split_threshold_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/"data.json"
            path.write_bytes(b"x"*10)
            self.assertIsNone(split_file(path,10))
            self.assertTrue(path.exists())
            payload=bytes(range(25)); path.write_bytes(payload)
            manifest=split_file(path,10)
            meta=json.loads(manifest.read_text())
            self.assertEqual([x["bytes"] for x in meta["parts"]],[10,10,5])
            self.assertFalse(path.exists())
            target=root/"restored.json"
            broken=root/meta["parts"][1]["file"]
            correct=broken.read_bytes(); broken.write_bytes(b"z"*10)
            with self.assertRaises(ValueError): join_parts(manifest,target)
            self.assertFalse(target.exists())
            broken.write_bytes(correct)
            self.assertEqual(join_parts(manifest,target).read_bytes(),payload)
            with self.assertRaises(FileExistsError): join_parts(manifest,target)
            path.write_bytes(b"small")
            self.assertIsNone(split_file(path,10))
            self.assertFalse(manifest.exists())
            self.assertFalse(list(root.glob("data.json.part*")))
    def test_split_exports_all_formats_and_gzip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); normal=root/"normal"; split=root/"split"; restored=root/"restored"
            rows=merge([record("Radio "+str(i)+" é",f"https://example.com/live/{i:02d}?q={i*i+17}","ES","pop","Manual") for i in range(12)])
            limit=250
            exports(normal,rows)
            exports(split,rows,part_bytes=limit)
            expected_split=set()
            compressed_parts=0
            for src in normal.rglob("*"):
                if not src.is_file() or src.name in ("index.json","index.json.gz"):
                    continue
                rel=src.relative_to(normal); dest=split/rel
                if src.stat().st_size>limit:
                    expected_split.add(rel.as_posix())
                    manifest=manifest_path(dest)
                    self.assertTrue(manifest.is_file(),str(rel))
                    self.assertFalse(dest.exists())
                    meta=json.loads(manifest.read_text())
                    self.assertTrue(all(0<x["bytes"]<=limit for x in meta["parts"]))
                    self.assertEqual(sum(x["bytes"] for x in meta["parts"]),src.stat().st_size)
                    rebuilt=join_parts(manifest,restored/rel)
                    self.assertEqual(rebuilt.read_bytes(),src.read_bytes(),str(rel))
                    if src.suffix==".gz": compressed_parts+=1
                else:
                    self.assertEqual(dest.read_bytes(),src.read_bytes(),str(rel))
                    self.assertFalse(manifest_path(dest).exists())
            self.assertGreater(compressed_parts,0)
            for ext in ("m3u","m3u8","json","xml","csv","pls","xspf"):
                self.assertIn("all."+ext,expected_split)
            index=join_parts(manifest_path(split/"index.json"),restored/"index.json")
            data=json.loads(index.read_text())
            self.assertEqual(set(data["split_files"]),expected_split)
            self.assertEqual(data["part_bytes"],limit)
            gz=split/"index.json.gz"
            if not gz.exists(): gz=join_parts(manifest_path(gz),restored/"index.json.gz")
            self.assertEqual(gzip.decompress(gz.read_bytes()),index.read_bytes())
    def test_publication_limit_guard(self):
        self.assertEqual(PART_BYTES,100_000_000)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); path=root/"test"
            with path.open("wb") as file: file.truncate(PART_BYTES)
            self.assertIsNone(split_file(path))
            check_tree(root)
            with path.open("ab") as file: file.write(b"x")
            with self.assertRaises(ValueError): check_tree(root)
    def test_encrypted_split_and_integrity(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"RADIODB_DB_PASSWORD":"offline-test-password-not-real"}):
            root=Path(d); sample=[{"name":"Sample","url":"https://example.com"}]
            seal(sample,root,"blacklist",part_bytes=30)
            self.assertEqual(unseal(root,"blacklist"),sample)
            manifest=json.loads((root/"blacklist.tar.gz.enc.manifest.json").read_text())
            self.assertGreater(len(manifest["parts"]),1)
            self.assertTrue(all(x["bytes"]<=30 for x in manifest["parts"]))
            p=root/manifest["parts"][0]["file"]; p.write_bytes(b"bad")
            with self.assertRaises(ValueError): unseal(root,"blacklist")

    def removal(self,number=7,scope="Specific stream URL"):
        return {"number":number,"title":"[Removal] Example","updatedAt":"2026-12-26T14:00:00Z",
            "body":"### Station name\n\nExample\n\n### Stream URL\n\nhttps://example.com/live\n\n### Country\n\nES\n\n### Removal scope\n\n"+scope+"\n\n### Removal reason\n\nCopyright / DMCA\n\n### Public explanation\n\nRights holder requests delisting.\n\n### Confirmation\n\n- [x] "+REMOVAL_CONFIRM}
    def test_archive_migration(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"RADIODB_DB_PASSWORD":"offline-test-password-not-real"}):
            root=Path(d); prev=root/"legacy"; state=root/"state"; updated=root/"updated"
            seal([],prev,"manual")
            seal({"radio_browser":[],"tunein":[],"crawl":{}},prev,"providers")
            with patch("sys.argv",["archive","restore",str(prev),str(state)]): archive_main()
            self.assertEqual(json.loads((state/"blacklist.json").read_text()),[])
            with patch("sys.argv",["archive","seal",str(state),str(updated)]): archive_main()
            self.assertEqual(unseal(updated,"blacklist"),[])
            (updated/"blacklist.tar.gz.enc.manifest.json").unlink()
            with patch("sys.argv",["archive","restore",str(updated),str(state)]),self.assertRaises(ValueError): archive_main()
    def test_rejected_issue_closed_and_locked(self):
        with patch("radiodb.close_issue.subprocess.check_output",return_value='{"state":"OPEN","updatedAt":"now"}'),patch("radiodb.close_issue.subprocess.run") as call:
            self.assertTrue(finish_issue(42,"Rejected: invalid stream","now"))
            self.assertEqual(call.call_args_list[0].args[0],["gh","issue","close","42","--reason","not planned","--comment","Rejected: invalid stream"])
            self.assertEqual(call.call_args_list[1].args[0],["gh","issue","lock","42","--reason","resolved"])
    def test_accepted_and_stale_issue_not_locked(self):
        with patch("radiodb.close_issue.subprocess.check_output",return_value='{"state":"OPEN","updatedAt":"now"}'),patch("radiodb.close_issue.subprocess.run") as call:
            self.assertTrue(finish_issue(43,"Accepted: included","now"))
            self.assertEqual(call.call_count,1)
            self.assertIn("completed",call.call_args.args[0])
            self.assertFalse(finish_issue(43,"Rejected: stale","earlier"))
            self.assertEqual(call.call_count,1)
    def test_lock_retries(self):
        error=subprocess.CalledProcessError(1,["gh","issue","lock"])
        with patch("radiodb.close_issue.subprocess.run",side_effect=[error,error,None]) as call,patch("radiodb.close_issue.time.sleep"):
            lock_issue(9)
            self.assertEqual(call.call_count,3)
    def test_pr_poll_workflow(self):
        workflow=Path(__file__).resolve().parents[1]/".github/workflows/bot-only.yml"
        content=workflow.read_text()
        self.assertNotIn("pull_request_target:",content)
        self.assertIn("workflow_dispatch:",content)
        self.assertIn("schedule:",content)
        script=textwrap.dedent(content.split("run: |\n",1)[1])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); fake=root/"gh"; log=root/"log"
            fake.write_text("#!"+sys.executable+"\n"+"""import os,sys,json
args=sys.argv[1:]
with open(os.environ["CALL_LOG"],"a") as f: print(json.dumps(args), file=f)
if args[:2]==["pr","list"]: print("101","102","103","104",sep=chr(10))
elif args[:2]==["pr","view"]: print("MERGED" if args[2]=="102" else "OPEN")
elif args[:2]==["api","--paginate"]:
    if "/104/" in args[2]: print("712")
elif args[0]=="api" and len(args)>2 and args[2]=="--jq":
    print("false" if args[1].endswith("/101") else "true")
""")
            fake.chmod(0o755)
            subprocess.run(["bash","-c",script],env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ["PATH"],CALL_LOG=str(log),REPO="example/RadioDB"),check=True)
            calls=[json.loads(line) for line in log.read_text().splitlines()]
            def find(predicate): return next(i for i,call in enumerate(calls) if predicate(call))
            for n in ("101","103"):
                comment=find(lambda c:c[:3]==["pr","comment",n])
                lock=find(lambda c:c[:3]==["api","--method","PUT"] and c[3].endswith("/"+n+"/lock"))
                close=find(lambda c:c[:3]==["pr","close",n])
                self.assertLess(comment,lock)
                self.assertLess(lock,close)
                self.assertNotIn("--comment",calls[close])
            unlock=find(lambda c:c[:3]==["api","--method","DELETE"] and c[3].endswith("/103/lock"))
            self.assertLess(unlock,find(lambda c:c[:3]==["pr","comment","103"]))
            self.assertFalse(any(c[:3]==["pr","comment","104"] for c in calls))
            self.assertTrue(any(c[:3]==["pr","close","104"] for c in calls))
            self.assertFalse(any(c[:3]==["pr","close","102"] for c in calls))
    def test_issue_classification(self):
        for title in ["Bug report","Random message","[Station] Incomplete","[DMCA] Incomplete"]:
            self.assertTrue(classify({"title":title,"number":3,"body":"hello"})[2])
        self.assertEqual(classify(self.removal())[0],"removal")
        self.assertIsNone(classify(self.removal())[2])
        self.assertTrue(classify(dict(self.removal(),body=self.removal()["body"].replace("- [x]","- [ ]")))[2])
    def test_redirects_and_blacklist(self):
        from types import SimpleNamespace
        def resp(status,location=None):
            return SimpleNamespace(status=status,headers={"Location":location} if location else {},close=lambda:None)
        s=SimpleNamespace(get=AsyncMock(side_effect=[resp(301,"/b"),resp(302,"/c"),resp(303,"/d"),resp(307,"/e"),resp(308,"/f"),resp(200)]))
        trace=[]
        self.assertEqual(asyncio.run(request(s,"https://example.com/a",trace=trace)).status,200)
        self.assertEqual(trace[-1],"https://example.com/f")
        self.assertEqual(len(trace),6)
        for dest,status in [("/b",403),("/b",500),("http://127.0.0.1/x",200),("/a",200)]:
            s=SimpleNamespace(get=AsyncMock(side_effect=[resp(302,dest),resp(status)]))
            with self.assertRaises(ProbeError): asyncio.run(request(s,"https://example.com/a"))
        s=SimpleNamespace(get=AsyncMock(side_effect=[resp(301,"/live"),resp(200)]))
        b=Blacklist([request_removal(self.removal())])
        with self.assertRaisesRegex(ProbeError,"Blacklisted"): asyncio.run(request(s,"https://example.com/a",blocked=b.has_url))
        self.assertEqual(s.get.await_count,1)
    def test_entire_station_and_alias(self):
        a=record("Example","https://example.com/live","ES","pop","Radio Browser",source_id="rb-1")
        a["aliases"]=["http://example.com/listen"]
        b=record("Example","https://example.net/live","ES","pop","TuneIn",source_id="s1")
        other=record("Example","https://example.org/live","FR","pop","TuneIn",source_id="s2")
        blacklist=Blacklist([])
        blacklist.apply(request_removal(self.removal(scope="Entire station")),[a,b,other])
        self.assertTrue(blacklist.matches(a))
        self.assertTrue(blacklist.matches(b))
        self.assertFalse(blacklist.matches(other))
        self.assertTrue(blacklist.has_url("http://example.com/listen"))
        self.assertEqual(len(blacklist.filter([a,b,other])),1)
        self.assertNotIn("aliases",merge([other])[0])
    def test_removal_only_snapshot(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"RADIODB_REMOVE_ONLY":"true"}):
            root=Path(d); state=root/"state"; state.mkdir(); out=root/"out"
            a=record("Example","https://example.com/live","ES","kids","Radio Browser")
            a["aliases"]=["https://example.com/alias"]
            b=record("Other","https://example.org/live","FR","pop","Manual")
            (state/"providers.json").write_text(json.dumps({"radio_browser":[a],"tunein":[],"crawl":{}}))
            (state/"manual.json").write_text(json.dumps([b]))
            (state/"blacklist.json").write_text("[]")
            issues=root/"issues.json"; issues.write_text(json.dumps([self.removal(),{"number":8,"title":"Bug","body":""}]))
            results=root/"results.json"
            asyncio.run(run(state,out,issues,results))
            self.assertEqual([x["name"] for x in json.loads((out/"all.json").read_text())],["Other"])
            self.assertNotIn("example.com", (out/"all.m3u").read_text())
            self.assertFalse((out/"countries/es.m3u").exists())
            self.assertTrue(Blacklist(json.loads((state/"blacklist.json").read_text())).has_url("https://example.com/alias"))
            self.assertEqual(len(json.loads(results.read_text())),2)
            self.assertEqual(json.loads((state/"providers.json").read_text())["radio_browser"],[])

if __name__=="__main__": unittest.main()
