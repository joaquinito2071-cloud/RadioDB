"""Issue-owner text challenge, durable RadioDB-only bans, and verified intake."""
import argparse
import calendar
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess

from . import archive
from .moderation import classify

BOT = "github-actions[bot]"
KINDS = ("captcha", "user-blocks")
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SAFE_MARKER = re.compile(r"<!-- radiodb-gate:[a-zA-Z0-9:-]+ -->")


def utcnow():
    return datetime.now(timezone.utc)


def uid(actor):
    value = (actor or {}).get("id")
    return str(value) if type(value) is int and value > 0 else None


def bot_comment(comment):
    actor = comment.get("user") or {}
    return actor.get("type") == "Bot" and actor.get("login") == BOT


def fingerprint(issue):
    # Bind approval to the exact title/body, the issue number and immutable
    # GitHub account ID, not a mutable login or user-written author field.
    raw = json.dumps([issue["number"], uid(issue.get("user")), issue.get("title"), issue.get("body")],
                     ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def add_months(now, count):
    year, month = divmod(now.year * 12 + now.month - 1 + count, 12)
    return now.replace(year=year, month=month + 1,
                       day=min(now.day, calendar.monthrange(year, month + 1)[1]))


def blocked(blocks, user_id, now):
    row = blocks.get(user_id, {})
    if row.get("permanent"):
        return True
    until = row.get("until")
    return bool(until and datetime.fromisoformat(until) > now)


def unauthorized(blocks, user_id, now):
    """Count only explicit third-party CAPTCHA attempts, once per comment."""
    if blocked(blocks, user_id, now):
        return None  # The current sanction is not extended by further comments.
    row = blocks.setdefault(user_id, {"attempts": 0, "strikes": 0})
    row["attempts"] += 1
    if row["attempts"] < 3:
        return None
    row["attempts"] = 0
    row["strikes"] = min(6, row["strikes"] + 1)
    level = row["strikes"]
    row["permanent"] = level == 6
    end = {1: lambda: now + timedelta(hours=24),
           2: lambda: now + timedelta(days=7),
           3: lambda: add_months(now, 1),
           4: lambda: add_months(now, 6),
           5: lambda: add_months(now, 12)}.get(level)
    row["until"] = end().isoformat() if end else None
    row["last_sanction_at"] = now.isoformat()
    return ("24 hours", "7 days", "1 month", "6 months", "1 year", "permanently")[level - 1]


def marker(number, key):
    return f"<!-- radiodb-gate:{int(number)}:{key} -->"


def queue_notice(record, number, key, text):
    tag = marker(number, key)
    if not any(n["marker"] == tag for n in record["notices"]):
        record["notices"].append({"marker": tag, "body": text + "\n\n" + tag})


def reject(record, message):
    record["status"] = "rejected"
    record["rejection"] = message


def fresh_challenge(record, issue, kind):
    nonce = secrets.token_hex(5)
    code = "".join(secrets.choice(ALPHABET) for _ in range(7))
    record.update(fingerprint=fingerprint(issue), status="pending", nonce=nonce,
                  answer=code[::-1], notices=[], approved=False, kind=kind)
    n = issue["number"]
    text = ("RadioDB text CAPTCHA — only the account that opened this issue may answer.\n\n"
            f"Reverse the order of these characters: `{' '.join(code)}`. "
            f"Post a **new comment** containing only `CAPTCHA {nonce} YOUR_ANSWER` "
            "(replace YOUR_ANSWER with the reversed characters, without spaces). "
            "Three incorrect answers close and lock this issue. "
            "Other accounts must not attempt this challenge. This is a lightweight text check, not proof of identity or rights.")
    queue_notice(record, n, f"challenge-{nonce}", text)


def process_issue(issue, comments, records, blocks, owner_id, now):
    """Pure state transition; caller persists encrypted state before notifications."""
    number = int(issue["number"])
    key = str(number)
    author = uid(issue.get("user"))
    if not author:
        return False
    current = fingerprint(issue)
    record = records.setdefault(key, {"owner": author, "attempts": 0, "cursor": 0, "notices": []})
    if record["owner"] != author:
        raise ValueError("Issue owner mismatch")
    if record.get("status") == "rejected":
        record["fingerprint"] = current
        return False
    if blocked(blocks, author, now):
        record["fingerprint"] = current
        reject(record, "Rejected: this account is currently restricted from RadioDB bot requests.")
        return False
    kind, _, error = classify(issue)
    if error:
        record["fingerprint"] = current
        reject(record, error)
        return False
    if record.get("fingerprint") != current:
        fresh_challenge(record, issue, kind)
    # Verify challenge messages using the actual GitHub Actions bot identity.
    # A forged marker in another account's comment cannot announce a challenge.
    posted = {m: int(c["id"]) for c in comments if bot_comment(c)
              for m in SAFE_MARKER.findall(c.get("body") or "")}
    record["notices"] = [n for n in record["notices"] if n["marker"] not in posted]
    challenge_marker = marker(number, f"challenge-{record['nonce']}")
    announcement = posted.get(challenge_marker)
    if (record["status"] == "pending" and announcement is None
            and not any(n["marker"] == challenge_marker for n in record["notices"])):
        fresh_challenge(record, issue, kind)
    new_removal = False
    for comment in sorted(comments, key=lambda x: int(x["id"])):
        cid = int(comment["id"])
        if cid <= record["cursor"]:
            continue
        record["cursor"] = cid
        if not announcement or cid <= announcement or bot_comment(comment):
            continue
        commenter = uid(comment.get("user"))
        if not commenter or (comment.get("user") or {}).get("type") != "User":
            continue
        body = (comment.get("body") or "").strip()
        if re.match(r"^CAPTCHA(?:\s|$)", body, flags=re.I):
            if commenter != author:
                duration = unauthorized(blocks, commenter, now)
                if duration:
                    queue_notice(record, number, f"sanction-{cid}",
                                 f"Repeated third-party CAPTCHA attempts were rejected. A RadioDB bot restriction was applied for {duration}.")
                continue
            if record["status"] != "pending":
                continue
            if blocked(blocks, commenter, now):
                reject(record, "Rejected: this account is currently restricted from RadioDB bot requests.")
                break
            parts = body.split()
            correct = (len(parts) == 3 and parts[1] == record["nonce"]
                       and parts[2].upper() == record["answer"])
            if correct:
                record["status"] = "verified"
                record["verified_at"] = now.isoformat()
                extra = ""
                if kind == "recovery":
                    extra = (f" For copyright, safety, legacy or third-party removals, the repository owner must also post "
                             f"`APPROVE RECOVERY {record['nonce']}` after verification. "
                             "The bot will check the stream before restoring the entry.")
                queue_notice(record, number, f"verified-{record['nonce']}",
                             "CAPTCHA verified. Your request is queued for RadioDB processing." + extra)
                new_removal = kind == "removal"
            else:
                record["attempts"] += 1
                if record["attempts"] >= 3:
                    reject(record, "Rejected: three incorrect CAPTCHA attempts. This issue is closed and locked.")
                    break
                queue_notice(record, number, f"incorrect-{cid}",
                             f"Incorrect CAPTCHA answer. {3 - record['attempts']} attempt(s) remaining.")
        elif (kind == "recovery" and record["status"] == "verified" and commenter == owner_id
              and body == f"APPROVE RECOVERY {record['nonce']}"):
            record["approved"] = True
            queue_notice(record, number, f"approved-{record['nonce']}",
                         "The repository owner approved this verified recovery request. Awaiting validation.")
    return new_removal


def verified_issues(issues, records, blocks, now):
    output = []
    for issue in issues:
        actor = uid(issue.get("user"))
        row = records.get(str(issue["number"]), {})
        if (actor and row.get("owner") == actor and row.get("status") == "verified"
                and row.get("fingerprint") == fingerprint(issue) and not blocked(blocks, actor, now)):
            output.append(dict(issue, requester_id=actor, recovery_approved=bool(row.get("approved")),
                               updatedAt=issue["updated_at"], createdAt=issue["created_at"]))
    return output


def repo():
    value = os.environ["GITHUB_REPOSITORY"]
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", value):
        raise ValueError("Invalid repository")
    return value


def api(endpoint, *args, paginate=False):
    command = ["gh", "api"]
    if paginate:
        command += ["--paginate", "--slurp"]
    raw = subprocess.check_output(command + [endpoint, *args], text=True)
    if not raw.strip():
        return None
    value = json.loads(raw)
    if paginate:
        return [item for page in value for item in page]
    return value


def list_issues():
    return [i for i in api(f"repos/{repo()}/issues?state=open&per_page=100", paginate=True)
            if "pull_request" not in i]


def list_comments(number):
    return api(f"repos/{repo()}/issues/{int(number)}/comments?per_page=100", paginate=True)


def path_data(folder, kind):
    return Path(folder) / (kind + ".json")


def load_state(folder):
    result = []
    for kind in KINDS:
        value = json.loads(path_data(folder, kind).read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Invalid moderation database")
        result.append(value)
    return result


def restore(source, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    source = Path(source)
    for kind in KINDS:
        value = archive.unseal(source, kind) if source.exists() else {}
        if not isinstance(value, dict):
            raise ValueError("Invalid moderation database")
        path_data(destination, kind).write_text(json.dumps(value), encoding="utf-8")


def seal(source, destination):
    for kind, value in zip(KINDS, load_state(source)):
        archive.seal(value, Path(destination), kind)


def scan(folder, actions_path):
    records, blocks = load_state(folder)
    before = json.dumps([records, blocks], sort_keys=True)
    owner_id = os.environ.get("GITHUB_REPOSITORY_OWNER_ID")
    if not owner_id:
        owner_id = str(api(f"repos/{repo()}")["owner"]["id"])
    actions = []
    dispatch = False
    for issue in list_issues():
        number = issue["number"]
        comments = list_comments(number) if issue.get("comments") else []
        dispatch |= process_issue(issue, comments, records, blocks, owner_id, utcnow())
        row = records.get(str(number))
        if not row:
            continue
        if row.get("status") == "rejected":
            actions.append({"number": number, "fingerprint": row["fingerprint"],
                            "close": True, "marker": marker(number, "rejected"),
                            "body": row["rejection"] + "\n\n" + marker(number, "rejected")})
        else:
            actions.extend(dict(notice, number=number, fingerprint=row["fingerprint"], close=False)
                           for notice in row["notices"])
    for kind, value in zip(KINDS, (records, blocks)):
        path_data(folder, kind).write_text(json.dumps(value), encoding="utf-8")
    Path(actions_path).write_text(json.dumps({"actions": actions, "dispatch": dispatch,
        "changed": before != json.dumps([records, blocks], sort_keys=True)}), encoding="utf-8")


def notify(actions_path):
    data = json.loads(Path(actions_path).read_text(encoding="utf-8"))
    for action in data["actions"]:
        endpoint = f"repos/{repo()}/issues/{int(action['number'])}"
        issue = api(endpoint)
        if issue["state"] != "open" or fingerprint(issue) != action["fingerprint"]:
            continue
        comments = list_comments(action["number"])
        has_notice = any(bot_comment(c) and action["marker"] in (c.get("body") or "") for c in comments)
        if not has_notice and not issue.get("locked"):
            try:
                api(endpoint + "/comments", "--method", "POST", "-f", "body=" + action["body"])
            except subprocess.CalledProcessError:
                if not api(endpoint).get("locked"):
                    raise
        if action["close"]:
            # Comment first, lock next, close without commenting again. If a
            # close fails after locking, the still-open issue is retried.
            api(endpoint + "/lock", "--method", "PUT", "-f", "lock_reason=resolved")
            api(endpoint, "--method", "PATCH", "-f", "state=closed", "-f", "state_reason=not_planned")
    if data["dispatch"]:
        subprocess.run(["gh", "workflow", "run", "update.yml", "--ref", "main",
                        "-f", "removal_only=true"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("restore", "seal", "scan", "filter", "notify"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "restore":
        restore(args.source, args.destination)
    elif args.action == "seal":
        seal(args.source, args.destination)
    elif args.action == "scan":
        scan(args.source, args.destination)
    elif args.action == "filter":
        records, blocks = load_state(args.source)
        args.destination.write_text(json.dumps(verified_issues(list_issues(), records, blocks, utcnow())), encoding="utf-8")
    else:
        notify(args.source)


if __name__ == "__main__":
    main()
