"""Generate public administrative DMCA case reports from committed blacklist state.

No AI service, external API, or free-text issue body is needed. The workflow
calls this only after the encrypted blacklist and updated catalogue are published.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from .model import COUNTRIES, clean

REASON = "Copyright / DMCA"


def issue_number(entry):
    number = entry["issue_number"]
    if type(number) is not int or number <= 0:
        raise ValueError("Invalid issue number in blacklist")
    return number


def utc_date(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    except (AttributeError, ValueError, OverflowError):
        pass
    return "Not recorded"


def station_label(value):
    """Treat the public station label as literal text, never Markdown or a link."""
    name = clean(value, 200)
    if not name or re.search(r"@|://|www\.|(?:\d[\s().+-]*){7,}", name, re.I):
        return "Not reproduced; see the original issue."
    # Markdown inline code with a delimiter longer than any user-supplied run.
    fence = "`" * (1 + max((len(s) for s in re.findall(r"`+", name)), default=0))
    return f"{fence} {name} {fence}"


def render_report(entry, repository):
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repository):
        raise ValueError("Invalid repository name")
    if entry["reason"] != REASON:
        raise ValueError("Not a copyright removal")
    number = issue_number(entry)
    country_code = entry.get("country_code", "ZZ")
    country = COUNTRIES.get(country_code, COUNTRIES["ZZ"])
    if country_code not in COUNTRIES:
        country_code = "ZZ"
    entire = entry.get("scope") == "Entire station"
    requested = "Entire station" if entire else "Specific stream URL"
    if entire and entry.get("station_identity"):
        effective = "Entire matching station, including known alternate streams."
        verification = "The submitted URL, station name and country matched a known catalogue candidate."
    elif entire:
        effective = "Specific URL and known aliases only."
        verification = "No matching URL/name/country combination was available to safely exclude the entire station."
    else:
        effective = "Specific URL and known aliases only."
        verification = "A URL-specific exclusion was requested; no entire-station match was required."
    count = entry.get("matched_candidates")
    if type(count) is not int or count < 0:
        count = "Not recorded"
    issue_url = f"https://github.com/{repository}/issues/{number}"
    return f"""# Copyright / DMCA removal report — Issue #{number}

**Status:** Administrative catalogue exclusion recorded and published.

## 1. Request

- **Original issue:** [#{number}]({issue_url})
- **Issue opened:** {utc_date(entry.get("issue_created_at"))}
- **Station:** {station_label(entry.get("station_name"))}
- **Country:** {country} ({country_code})
- **Reported reason:** Copyright / DMCA
- **Requested scope:** {requested}

The form included a public explanation and a confirmed declaration that the
requester is the rights holder, an authorized representative, or has a
legitimate reason to request removal. The explanation is available in the
original issue; neither the declaration nor the claim is independently verified.

## 2. Catalogue processing

- **Blacklist recorded:** {utc_date(entry.get("recorded_at"))}
- **Effective scope:** {effective}
- **Matching candidates at recording:** {count}

{verification}

The exclusion was saved in RadioDB's encrypted blacklist and applied to the
published catalogue. Future imports from Radio Browser, TuneIn and manual
requests are checked against the blacklist, including known URL aliases.
This report records processing of the request, not the number of unique live
streams affected.

## 3. Outcome and limitations

RadioDB excludes the applicable entries from its generated lists. This
administrative action does not remove content from broadcaster servers or
third-party directories, nor erase historical downloads or Git objects.
It is not a legal determination, an independently verified copyright claim,
or a formal DMCA notice to GitHub.

## 4. Data handling

The public report does not reproduce the blocked stream URLs, redirects,
claimant contact details, private evidence or the free-text claim.
The encrypted blacklist retains the technical exclusion records. See the
original issue for the public submission.

---

Generated automatically by RadioDB's Python report generator from the
published blacklist record.
"""


def generate(blacklist_path, output_dir, repository):
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repository):
        raise ValueError("Invalid repository name")
    # The first run may have no prior snapshot and no accepted requests.
    entries = json.loads(blacklist_path.read_text(encoding="utf-8")) if blacklist_path.exists() else []
    if not isinstance(entries, list):
        raise ValueError("Invalid blacklist")
    output_dir.mkdir(parents=True, exist_ok=True)
    created = 0
    for entry in entries:
        if entry.get("reason") != REASON:
            continue
        path = output_dir / f"issue-{issue_number(entry):06d}.md"
        # Immutable case history: edits/reopens and later alias discovery must
        # not silently rewrite an already published report.
        if not path.exists() and not path.is_symlink():
            report = render_report(entry, repository)
            with path.open("x", encoding="utf-8", newline="\n") as f:
                f.write(report)
            created += 1
        recovery = entry.get("recovery_issue_number")
        if entry.get("restored_at") and type(recovery) is int and recovery > 0:
            restored = output_dir / f"recovery-{recovery:06d}.md"
            if not restored.exists() and not restored.is_symlink():
                number = issue_number(entry)
                report = (
                    f"# Copyright / DMCA catalogue recovery — Issue #{recovery}\n\n"
                    f"- Original removal: [#{number}](https://github.com/{repository}/issues/{number})\n"
                    f"- Recovery request: [#{recovery}](https://github.com/{repository}/issues/{recovery})\n"
                    f"- Restored: {utc_date(entry['restored_at'])}\n\n"
                    "The verified recovery request received repository-owner approval and passed public stream validation. "
                    "The specified exclusion is no longer active; other exclusions remain in force. "
                    "The original administrative removal report is retained as historical evidence. "
                    "This is not a legal determination or an instruction to bypass access controls.\n"
                )
                with restored.open("x", encoding="utf-8", newline="\n") as f:
                    f.write(report)
                created += 1
    print(f"Generated {created} new copyright removal report(s).")
    return created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blacklist", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("repository")
    args = parser.parse_args()
    generate(args.blacklist, args.output, args.repository)


if __name__ == "__main__":
    main()
