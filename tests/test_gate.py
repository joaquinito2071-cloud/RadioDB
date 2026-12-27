import asyncio
from datetime import datetime, timezone, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from radiodb import gate
from radiodb.moderation import Blacklist, REMOVAL_CONFIRM, RECOVERY_CONFIRM, STATION_CONFIRM
from radiodb.recovery import process_recoveries


def issue(number=10, author=100, kind="station"):
    if kind=="station":
        body = ("### Station name\n\nExample\n\n### Stream URL\n\nhttps://example.com/live\n\n"
                "### Country\n\nES\n\n### Confirmation\n\n- [x] "+STATION_CONFIRM)
        title="[Station] Example"
    elif kind=="removal":
        body = ("### Station name\n\nExample\n\n### Stream URL\n\nhttps://example.com/live\n\n"
                "### Country\n\nES\n\n### Removal reason\n\nCopyright / DMCA\n\n"
                "### Removal scope\n\nSpecific stream URL\n\n### Public explanation\n\nRequest\n\n### Confirmation\n\n- [x] "+REMOVAL_CONFIRM)
        title="[Removal] Example"
    else:
        body = ("### Original removal issue\n\n10\n\n### Station name\n\nExample\n\n### Stream URL\n\nhttps://example.com/live\n\n"
                "### Country\n\nES\n\n### Public explanation\n\nRequest\n\n### Confirmation\n\n- [x] "+RECOVERY_CONFIRM)
        title="[Recovery] Example"
    return {"number":number,"user":{"id":author,"login":"author","type":"User"},"title":title,"body":body,
            "created_at":"2026-01-01T00:00:00Z","updated_at":"2026-01-01T00:00:00Z"}


def comment(cid, body, who=100, bot=False):
    return {"id":cid,"body":body,"user":{"id":who,"type":"Bot" if bot else "User",
                                      "login":gate.BOT if bot else "user"}}


class GateTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,1,31,12,tzinfo=timezone.utc)
        self.records={};self.blocks={};self.i=issue()
        gate.process_issue(self.i,[],self.records,self.blocks,"999",self.now)
        self.row=self.records["10"]
        self.challenge=comment(1,self.row["notices"][0]["body"],bot=True)

    def scan(self, comments):
        return gate.process_issue(self.i,comments,self.records,self.blocks,"999",self.now)

    def answer(self):
        return f"CAPTCHA {self.row['nonce']} {self.row['answer']}"

    def test_owner_only_and_replay(self):
        others=[comment(n,self.answer(),200) for n in (2,3,4)]
        self.scan([self.challenge,*others])
        self.assertEqual(self.row["status"],"pending")
        self.assertEqual(self.row["attempts"],0)
        self.assertTrue(gate.blocked(self.blocks,"200",self.now))
        self.assertEqual(self.blocks["200"]["strikes"],1)
        self.scan([self.challenge,*others])
        self.assertEqual(self.blocks["200"]["strikes"],1)
        self.scan([self.challenge,*others,comment(5,self.answer())])
        self.assertEqual(self.row["status"],"verified")
        self.assertEqual(gate.verified_issues([self.i],self.records,self.blocks,self.now)[0]["requester_id"],"100")

    def test_blocked_account_cannot_submit_own_request(self):
        for _ in range(3):
            gate.unauthorized(self.blocks, "200", self.now)
        banned_issue=issue(99, author=200)
        gate.process_issue(banned_issue,[],self.records,self.blocks,"999",self.now)
        self.assertEqual(self.records["99"]["status"],"rejected")
        self.assertEqual(gate.verified_issues([banned_issue],self.records,self.blocks,self.now),[])

    def test_three_wrong_answers_terminal(self):
        self.scan([self.challenge,*[comment(n,"CAPTCHA "+self.row["nonce"]+" wrong") for n in (2,3,4)]])
        self.assertEqual(self.row["status"],"rejected")
        self.scan([self.challenge,comment(5,self.answer())])
        self.assertEqual(self.row["status"],"rejected")
        self.assertEqual(gate.verified_issues([self.i],self.records,self.blocks,self.now),[])

    def test_forged_marker_and_edit(self):
        self.scan([comment(1,self.challenge["body"],200),comment(2,self.answer())])
        self.assertEqual(self.row["status"],"pending")
        self.challenge=comment(3,self.row["notices"][0]["body"],bot=True)
        self.scan([self.challenge,comment(4,self.answer())])
        self.assertEqual(self.row["status"],"verified")
        self.i["body"] = self.i["body"].replace("Example","Renamed")
        self.assertEqual(gate.verified_issues([self.i],self.records,self.blocks,self.now),[])
        self.scan([self.challenge,comment(4,self.answer())])
        self.assertEqual(self.row["status"],"pending")

    def test_sanction_escalation_calendar(self):
        when=self.now
        durations=["24 hours","7 days","1 month","6 months","1 year","permanently"]
        for level,duration in enumerate(durations,1):
            self.assertIsNone(gate.unauthorized(self.blocks,"200",when))
            self.assertIsNone(gate.unauthorized(self.blocks,"200",when))
            self.assertEqual(gate.unauthorized(self.blocks,"200",when),duration)
            self.assertEqual(self.blocks["200"]["strikes"],level)
            self.assertTrue(gate.blocked(self.blocks,"200",when))
            if level<6:
                expire=datetime.fromisoformat(self.blocks["200"]["until"])
                self.assertIsNone(gate.unauthorized(self.blocks,"200",when))
                self.assertFalse(gate.blocked(self.blocks,"200",expire))
                when=expire
        self.assertTrue(gate.blocked(self.blocks,"200",when+timedelta(days=3650)))

    def test_recovery_owner_approval(self):
        self.i=issue(12,kind="recovery")
        gate.process_issue(self.i,[],self.records,self.blocks,"999",self.now)
        row=self.records["12"]
        challenge=comment(10,row["notices"][0]["body"],bot=True)
        answer=f"CAPTCHA {row['nonce']} {row['answer']}"
        approval=f"APPROVE RECOVERY {row['nonce']}"
        self.scan([challenge,comment(11,answer),comment(12,approval,200)])
        self.assertFalse(row["approved"])
        self.scan([challenge,comment(13,approval,999)])
        self.assertTrue(row["approved"])
        self.assertTrue(gate.verified_issues([self.i],self.records,self.blocks,self.now)[0]["recovery_approved"])

    def test_encrypted_state(self):
        with tempfile.TemporaryDirectory() as td, patch.dict("os.environ",{"RADIODB_DB_PASSWORD":"offline-test-password-long-enough"}):
            root=Path(td)
            gate.restore(root/"missing",root/"state")
            gate.path_data(root/"state","captcha").write_text('{"10":{"status":"verified"}}')
            gate.path_data(root/"state","user-blocks").write_text('{"200":{"strikes":1}}')
            gate.seal(root/"state",root/"encrypted")
            self.assertTrue((root/"encrypted"/"user-blocks.tar.gz.enc").exists())
            self.assertFalse(any(p.suffix==".json" and not p.name.endswith(".manifest.json") for p in (root/"encrypted").iterdir()))
            gate.restore(root/"encrypted",root/"restored")
            self.assertEqual(gate.load_state(root/"restored")[1],{"200":{"strikes":1}})


class RecoveryTests(unittest.TestCase):
    def test_protected_recovery_and_other_exclusion(self):
        entry={"issue_number":10,"url":"https://example.com/live","station_name":"Example",
               "country_code":"ES","reason":"Copyright / DMCA","scope":"Specific stream URL",
               "requester_id":"100"}
        request=dict(issue(12,kind="recovery"), requester_id="100", recovery_approved=False)
        manual=[]; b=Blacklist([dict(entry)])
        tuning=type("Tune",(),{"search":AsyncMock(return_value=[])})()
        with patch("radiodb.recovery.validate",new=AsyncMock(return_value=("https://example.com/live",None))) as validate:
            results,changed=asyncio.run(process_recoveries(None,[request],b,manual,[],tuning,True))
            self.assertFalse(changed);validate.assert_not_awaited()
            request["recovery_approved"]=True
            other=dict(entry,issue_number=11)
            b=Blacklist([dict(entry),other])
            results,changed=asyncio.run(process_recoveries(None,[request],b,manual,[],tuning,True))
            self.assertFalse(changed);self.assertTrue(results[0]["message"].startswith("Rejected"))
            b=Blacklist([dict(entry)])
            results,changed=asyncio.run(process_recoveries(None,[request],b,manual,[],tuning,True))
            self.assertTrue(changed);self.assertFalse(b.has_url(entry["url"]))
            self.assertEqual(b.entries[0]["recovery_issue_number"],12)
            self.assertEqual(len(manual),1)


if __name__=="__main__":
    unittest.main()
