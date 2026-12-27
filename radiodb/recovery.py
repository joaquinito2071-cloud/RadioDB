"""Restoration of a single, exactly identified blacklist case after verification."""
from datetime import datetime, timezone

from .model import normalized, record, same_station
from .moderation import Blacklist, classify, response
from .net import validate, valid_publish_url
from .sources import DIRECTORY_ERRORS

PROTECTED = {"Copyright / DMCA", "Privacy or safety"}


async def process_recoveries(session, issues, blacklist, manual, providers, tuning, directories_ok):
    results = []
    restored = False
    for issue in issues:
        kind, req, error = classify(issue)
        if kind != "recovery" or error:
            continue
        entry = next((e for e in blacklist.entries if e["issue_number"] == req["original_issue"]), None)
        if (not entry or req["url"] not in {entry["url"], *entry.get("aliases", [])}
                or normalized(req["station_name"]) != normalized(entry["station_name"])
                or req["country_code"] != entry["country_code"]):
            results.append(response(issue, "Rejected: no matching removal case. Check the original issue, URL, station and country."))
            continue
        if entry.get("restored_at"):
            message = ("Accepted: this recovery was already recorded." if entry.get("recovery_issue_number")==req["issue_number"]
                       else "Rejected: this removal case was already restored.")
            results.append(response(issue, message))
            continue
        # A text challenge is not proof of copyright entitlement. The repository
        # owner alone can approve protected, legacy or third-party restorations.
        if (entry.get("reason") in PROTECTED or not entry.get("requester_id")
                or entry.get("requester_id") != req.get("requester_id")) and not req["approved"]:
            continue
        remaining = Blacklist([e for e in blacklist.entries if e is not entry])
        candidate = record(entry["station_name"], req["url"], entry["country_code"], "", "Manual",
                           source_id=str(req["issue_number"]))
        if remaining.matches(candidate):
            results.append(response(issue, "Rejected: another active removal case still blocks this station or stream."))
            continue
        trace = []
        good,error = await validate(session, req["url"], remaining.has_url, trace)
        if not good or not valid_publish_url(good):
            results.append(response(issue, "Rejected: the recovery URL did not pass public audio validation; the blacklist was not changed."))
            continue
        candidate.update(url=good, aliases=sorted({req["url"],*(u for u in trace if valid_publish_url(u))}-{good}))
        if remaining.matches(candidate):
            results.append(response(issue, "Rejected: another active removal case blocks the resolved stream."))
            continue
        known_manual = [s for s in entry.get("restorable_manual", []) if not remaining.matches(s)]
        listed = any(same_station(candidate, p) for p in providers if not remaining.matches(p))
        if not listed and not known_manual:
            # Legacy cases may not retain prior manual metadata. Only add a new
            # manual candidate after both provider directories can be checked.
            if not directories_ok:
                continue
            try:
                names = await tuning.search(candidate["name"])
            except DIRECTORY_ERRORS:
                continue
            if any(normalized(n)==normalized(candidate["name"]) for n in names):
                listed = True
        entry["restored_at"] = datetime.now(timezone.utc).isoformat()
        entry["recovery_issue_number"] = req["issue_number"]
        blacklist.refresh()
        restored = True
        manual.extend(known_manual)
        if not listed and not known_manual:
            manual.append(candidate)
        results.append(response(issue, "Accepted: the verified stream's removal case was restored. Other exclusions remain active; catalogue entries must still pass stream validation."))
    return results, restored
