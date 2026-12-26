import asyncio
import gzip
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch,AsyncMock
import xml.etree.ElementTree as ET
from radiodb.model import record,merge,categories,country_code,same_station
from radiodb.net import safe_url, public_ip,looks_audio,playlist_links,ProbeError
from radiodb.sources import tune_url,xml_document,TuneIn
from radiodb.archive import seal,unseal
from radiodb.export import exports
from radiodb.run import issue_fields,request_station,valid_publish_url,validate_many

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
        issue={"number":22,"body":"### Station name\n\nExample\n\n### Stream URL\n\nhttps://example.com/live\n\n### Country\n\nES\n\n### Category / tags\n\nKids"}
        self.assertEqual(request_station(issue)["country"],"Spain")
        with self.assertRaises(ProbeError): request_station({"number":1,"body":"anything"})
    def test_directory(self):
        self.assertEqual(tune_url("http://opml.radiotime.com/Browse.ashx?id=r0"),"https://opml.radiotime.com/Browse.ashx?id=r0")
        self.assertIsNone(tune_url("https://example.com"))
        with self.assertRaises(ProbeError): xml_document(b'<!DOCTYPE x [<!ENTITY x "a">]><x/>')
        sample=b'<opml><head><status>200</status></head><body><outline type="link" text="Spain" URL="http://opml.radiotime.com/Browse.ashx?id=r1"/><outline type="audio" text="Example" guide_id="s1" URL="http://opml.radiotime.com/Tune.ashx?id=s1"/></body></opml>'
        t=TuneIn(None)
        t.get=AsyncMock(return_value=sample)
        jobs=asyncio.run(t.browse({"url":"https://opml.radiotime.com/Browse.ashx?id=r0","cc":"ZZ"}))
        self.assertEqual(jobs[0]["cc"],"ES")
        self.assertEqual(jobs[1]["kind"],"station")
    def test_invalid_not_published(self):
        a=record("Good","https://example.com/live","ES","pop","Radio Browser")
        b=record("Bad","https://example.org/live","ES","pop","Radio Browser")
        async def mock(_,url): return (url,None) if "example.com" in url else (None,"HTTP 403")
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
    def test_encrypted_split_and_integrity(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"RADIODB_DB_PASSWORD":"offline-test-password-not-real"}):
            root=Path(d); sample=[{"name":"Sample","url":"https://example.com"}]
            seal(sample,root,"manual",part_bytes=30)
            self.assertEqual(unseal(root,"manual"),sample)
            manifest=json.loads((root/"manual.tar.gz.enc.manifest.json").read_text())
            self.assertGreater(len(manifest["parts"]),1)
            self.assertTrue(all(x["bytes"]<=30 for x in manifest["parts"]))
            p=root/manifest["parts"][0]["file"]; p.write_bytes(b"bad")
            with self.assertRaises(ValueError): unseal(root,"manual")

if __name__=="__main__": unittest.main()
