# RadioDB

**Languages:** English · [Español](docs/README.es.md) · [Français](docs/README.fr.md) · [Português](docs/README.pt.md) · [Italiano](docs/README.it.md) · [Deutsch](docs/README.de.md)

An automated, bot-only directory of public internet radio stations. RadioDB publishes **station metadata and links only**, not audio recordings. It checks every published HTTP(S) stream from the runner before including it.

## Native packages and automatic releases

The [Python release workflow](.github/workflows/python-release.yml) runs only
when files under `radiodb/` ending in `.py` change in a push to `main`.
It runs the offline tests, builds Python packages and native console programs
for Windows and Linux only, tests the resulting packages, then
publishes the full set to [GitHub Releases](https://github.com/joaquinito2071-cloud/RadioDB/releases).
No packages are published to PyPI. Each build receives a unique PEP 440 version
`0.1.<workflow run number>` and a matching Git tag. A retry of the same run
preserves the version and previously published assets. Updates to the data
branch, playlists, databases, DMCA reports, README files and workflow-only
changes do not trigger a Python release.

| Platform | Release assets | Architecture |
| --- | --- | --- |
| Python | `.whl`, source `.tar.gz` | Python 3.12+ |
| Windows | `.exe`, portable `.zip` | x64 |
| Debian / Ubuntu | `.deb` | x64, ARM64 |
| Fedora / RPM-compatible | `.rpm` | x64, ARM64 |
| Arch Linux | `.pkg.tar.zst` | x64, ARM64 |
| Linux portable (glibc 2.35+) | `.tar.gz` | x64, ARM64 |
| Alpine Linux 3.23 | `.apk` | noarch |

The Windows and glibc Linux executables bundle Python and its dependencies
with PyInstaller and run on their own target platform. The installed executables
must pass a real encrypted archive round-trip (AES-GCM and scrypt), export and
TLS initialization before release. Alpine's APK is a real
Alpine Linux console package, not an Android application. It contains the
Python modules and country data, and installs the native Alpine Python
dependencies using the system package manager. Native binaries support Linux
systems with glibc 2.35 or newer (for example Debian 12, Ubuntu 22.04 and Fedora
versions with a suitable glibc); Alpine uses musl. The packages are unsigned
(no code signing credentials are configured). Verify the
`SHA256SUMS` file from the release before installation; platform security
policies can block unsigned packages. The release manifest requires exactly 13 distribution files (Windows, Linux
and Python) plus SHA256SUMS and rejects any unexpected asset. All packages are
checked to be at most 100 MB. GitHub Releases contain source code and tools only, never generated
catalogues, encrypted blacklist snapshots or passwords.

### Using the command-line tools

Download the correct file for your operating system and architecture (or
install the downloaded wheel using `python -m pip install /path/to/file.whl`).
For Windows, run the downloaded executable in PowerShell, e.g.
`./radiodb-0.1.1-windows-x64.exe --help` (replace the version with the
actual filename). Native system installers install a `radiodb` command.
For Linux: install the DEB with `sudo apt install ./file.deb`, the RPM
with your distribution's package manager, or the Arch package with
`sudo pacman -U ./file.pkg.tar.zst`. On Alpine 3.23, a verified unsigned
local APK can be installed with `apk add --allow-untrusted ./file.apk`
as root (this exception does not disable verification globally). For a manually
extracted portable executable, use its full path or add it to PATH.

```bash
radiodb --version
radiodb --help
radiodb self-test
radiodb run ./state ./out ./issues.json ./results.json
radiodb parts join ./all.json.manifest.json
radiodb dmca ./state/blacklist.json ./dmca owner/repository
```

The same commands are available as `python -m radiodb` from the wheel or
source checkout. The older module-specific commands remain available.
The `ack` and `triage` commands additionally need GitHub CLI and an
authorized GitHub token; encrypted snapshot operations need the existing
`RADIODB_DB_PASSWORD`. Installing RadioDB does not create GitHub automation
or fetch or publish radios until the relevant command is explicitly run.

## Downloads

The bot publishes the latest snapshot to the [data branch](https://github.com/joaquinito2071-cloud/RadioDB/tree/data). Files appear after the first successful run:

| Format | Worldwide download | GZIP |
| --- | --- | --- |
| M3U | [all.m3u](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.m3u) | [all.m3u.gz](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.m3u.gz) |
| M3U8 | [all.m3u8](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.m3u8) | [all.m3u8.gz](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.m3u8.gz) |
| JSON | [all.json](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.json) | [all.json.gz](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.json.gz) |
| XML | [all.xml](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.xml) | [all.xml.gz](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.xml.gz) |
| CSV | [all.csv](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.csv) | [all.csv.gz](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.csv.gz) |
| PLS | [all.pls](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.pls) | [all.pls.gz](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.pls.gz) |
| XSPF | [all.xspf](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.xspf) | [all.xspf.gz](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all.xspf.gz) |

- [Group by category (M3U)](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/all-by-category.m3u)
- [Index of countries, categories and sources](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/index.json)
- [Generation status](https://raw.githubusercontent.com/joaquinito2071-cloud/RadioDB/data/status.json)
- Countries: `countries/es.m3u`, `countries/fr.json.gz`, etc.; categories: `categories/children-family.m3u`, `categories/news.xml.gz`, etc.; sources: `sources/radio-browser.m3u`, `sources/tunein.m3u`, `sources/manual.m3u`. Missing groups are not created.
- Worldwide M3U groups by English country name; the category variant uses the primary English category. Station names retain their original spelling. Every original and every GZIP file is published independently: files at or below 100 MB keep their ordinary filenames, and larger files are published as numbered parts.

### Large file downloads (100 MB maximum per part)

The limit is exactly **100,000,000 bytes** (decimal MB) for **each** exported file, for both normal and compressed formats (M3U/M3U8, JSON, XML, CSV, PLS, XSPF, GZIP and the catalogue index). It applies to worldwide, category, country and source lists. If one file is larger than the limit, download its corresponding parts instead of the usual single-file link. For example, a 225 MB JSON file appears as:

- `all.json.part0001` — 100 MB
- `all.json.part0002` — 100 MB
- `all.json.part0003` — 25 MB
- `all.json.manifest.json` — ordered filenames, lengths and SHA-256 checksums

If the independently generated `all.json.gz` also exceeds the limit, it is split into `all.json.gz.part0001`, etc., with its own `all.json.gz.manifest.json`. If it fits, it remains a normal `.gz` file. The same convention applies to all formats. The catalogue `index.json` lists the split filenames under `split_files`; if the index itself is large, start with `index.json.manifest.json` or the GZIP version.

Parts are consecutive byte ranges, **not standalone playlists, JSON documents or GZIP files**. Download the matching manifest and all its parts into one folder, then from the repository's main branch run:

```bash
python -m radiodb.parts join /path/to/all.json.manifest.json
python -m radiodb.parts join /path/to/all.json.gz.manifest.json
```

The Python reassembly command validates both the individual parts and the reconstructed file using SHA-256. It does not overwrite existing output. Extract GZIP only after reassembling all its parts. The publication workflow checks every final file against the 100 MB limit before pushing the generated branch.


## Sources and validation

- [Radio Browser](https://api.radio-browser.info/): requested endpoint `http://all.api.radio-browser.info/json/stations?limit=999999999`, using HTTPS for transport.
- [TuneIn OPML](https://opml.radiotime.com/Browse.ashx?id=r0&format=all): requests `format=all` on all OPML browse, tune and search calls (including navigation and directory redirects), preserving other query parameters. Conservatively crawls public station links, not podcasts or paid streams. The default 600 requests per run, at most approximately 1/s, resume using an encrypted checkpoint; this is **incremental discovery**, not a guarantee of complete TuneIn coverage. Access failures or rate limits are not bypassed. Use this integration only where you have permission to access and redistribute the directory metadata; TuneIn is not an official supported public bulk-export API. Disable with repository variable `RADIODB_TUNEIN=false` if access is not authorized. You can reduce the request budget using `RADIODB_TUNEIN_BUDGET`.
- Manual requests are verified against Radio Browser and a TuneIn station-name search; if a source is unavailable, the request waits. Names matching exactly after normalization (and, where available, country) count as duplicates. This is a conservative heuristic, not a guarantee of identifying every alias.
- Bounded GET checks reject HTTP errors (including 403, 429 and 5xx), timeouts, empty/HTML responses, finite media downloads without ICY stream headers, private/internal IPs, credentials and common signed/expiring URLs. Redirects with HTTP status 301, 302, 303, 307 and 308 are followed through at most five hops, including relative Location headers. Redirect loops, private destinations, missing Location, blacklisted destinations and non-audio final responses are rejected; only a verified final 200/206 stream is accepted. M3U/PLS and unencrypted HLS are followed with bounded playlist depth; HLS must expose media. Only a small sample is inspected in memory and immediately discarded. No DRM bypass, no recordings, no audio downloads in the catalogue.
- URLs deduplicate globally; one station may have multiple distinct stream URLs and appear in multiple categories. Every output contains only entries validated during that run. Validity depends on location and time; some working servers may block GitHub runners or be temporarily unavailable. Unchecked entries on a time-limited run are excluded and can return on a later pass.
- A successfully discovered provider catalogue may shrink if streams are unavailable. A failed Radio Browser request rechecks previously known entries. If no stations pass validation, publication aborts without replacing the prior snapshot.

## Station requests / bot-only

Open [a station request](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=station.yml) if the radio is missing from both directories. Enter the official station name, an authorized public direct stream URL and country; add English categories, language and homepage if known. Do not post passwords or keys: issues are public. The next successful bot cycle replies and closes accepted or rejected requests. Rejected issues are closed as not planned and their conversations are automatically locked using GitHub’s resolved reason; accepted issues are closed normally without locking. Requests blocked by an unavailable source remain open. Invalid links are never added. Issues other than correctly formed station, removal and recovery requests are automatically rejected, closed and locked by the issue-triage workflow (including incomplete forms). Pull requests are automatically rejected, locked and closed by a separate trusted scheduled workflow every five minutes (UTC minute 2, 7, 12, etc.), with a manual Run workflow option and an initial push trigger. The workflow never checks out or executes contribution code, and does not request `pull_request_target` or repository secrets. It uses only the GitHub token's pull-request write permission and handles up to 100 open PRs per pass; failed operations are retried on later passes. GitHub may delay scheduled runs, so rejection is not necessarily immediate. Locks stop further comments from users without moderation permissions; maintainers can still unlock them. The bot posts its rejection comment before locking, then closes the PR without commenting again. A previously locked but open PR is temporarily unlocked only to publish a missing rejection comment and is relocked; the bot checks for its previous rejection comment to avoid duplicates on retries. The lock operation retries transient failures and marks the workflow failed if it cannot complete. No Actions policy exception for `pull_request_target` is needed. Only the maintainer configures the bot; do not manually edit the generated branch.

## Issue-owner CAPTCHA and user restrictions

All valid manual station, removal (including DMCA) and recovery requests
must pass a text CAPTCHA before the data workflow can process them. The bot
posts a randomized text challenge. Reply with a **new comment** in the exact
format shown by the bot (`CAPTCHA <challenge-id> <answer>`). Only the immutable
GitHub account ID of the issue author is accepted; a change to the issue title
or body invalidates the previous verification and generates a new challenge.
Three incorrect answers by the author close and lock that issue. Editing a
comment does not earn another attempt. The text puzzle is a lightweight
challenge, not a strong automated-bot detector or proof of legal entitlement.

Other accounts must not submit CAPTCHA answers on someone else's issue.
Every three explicit third-party CAPTCHA attempts (even correct answers)
trigger a RadioDB bot restriction, including attempts across multiple issues.
Replayed comments are not counted again. Subsequent sets of three attempts
after an existing restriction expires escalate as follows:

| Violation | Restriction |
| --- | --- |
| First | 24 hours |
| Second | 7 days |
| Third | 1 calendar month |
| Fourth | 6 calendar months |
| Fifth | 1 calendar year |
| Sixth and later | Permanent |

While restricted, the user's own requests are rejected and locked and their
answers are ignored. Attempts during an existing restriction do not extend
it. This is a **RadioDB bot ban**, not a GitHub-wide or personal-account
block: the repository Actions token cannot block users from the owner's
personal account. The bot never requests a personal access token. The
restriction applies to the bot even if the GitHub username changes.
Regular discussion comments without an explicit CAPTCHA command do not
count as attempts.

The [moderation workflow](.github/workflows/issue-triage.yml) handles opened,
edited and reopened issues and new issue comments; a five-minute scheduled
scan reconciles open issues and comments in case queued events are missed.
The bot processes comments still visible when it scans them. It persists
state before posting responses or closing issues. The data workflow accepts
only an exact verified issue revision from that encrypted state and never
executes contribution code. If verification state is unavailable, no issue
request is accepted. Verified manual and recovery requests wait for the next
full catalogue update.

The bot-only `moderation` branch contains `captcha.tar.gz.enc` and
`user-blocks.tar.gz.enc`, each encrypted using AES-256-GCM and scrypt with
the existing `RADIODB_DB_PASSWORD` secret. These archives use the same
100 MB numbered-part and SHA-256 manifest format as the internal databases.
Only minimal issue/challenge state, immutable account IDs, counters and
restriction durations are retained; no plaintext is committed. Do not edit
or delete the moderation branch or change its encryption password without
migration.

### Recover a blacklisted radio

Open the [recovery form](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=recovery.yml)
using the original removal issue number, exact blocked URL, station, country
and public reason. Complete your CAPTCHA and wait for the next full update.
The bot verifies the stream and checks all other active exclusions. A
non-copyright/non-safety removal can be recovered automatically by its original
verified requester; copyright, privacy/safety, legacy or third-party cases
require an explicit approval by the repository owner after verification:
`APPROVE RECOVERY <challenge-id>` (the bot displays the exact command).
CAPTCHA verification does not itself justify reversing a copyright claim.

A successful recovery deactivates only that identified removal case; the
encrypted audit record is retained and other active blacklist entries still
apply. Previously removed manual stations are rechecked, and any newly
created manual candidate must satisfy directory and stream checks. A failed
or inaccessible stream is not restored. Copyright recovery reports appear in
`dmca/recovery-000123.md` where 123 is the recovery issue number; the
original removal report remains unchanged.

## Removal requests and blacklist

Use the [removal / copyright concern form](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=removal.yml) with the exact public stream URL, station name, country, scope, reason, brief public explanation and declaration. The accepted title prefixes are `[Removal]`, `[DMCA]` and `[Takedown]`; ordinary text-only issues are not accepted. The form supports copyright/DMCA concerns, broadcaster requests, privacy/safety and other legitimate reasons.

A CAPTCHA-verified complete request is treated as an **administrative catalogue delisting**, not a finding of infringement. The bot does not verify the claimant's legal entitlement. For a formal GitHub DMCA notice, use [GitHub's official process](https://docs.github.com/en/site-policy/content-removal-policies/guide-to-submitting-a-dmca-takedown-notice). Never publish private contact details or confidential evidence in a public issue; use an appropriate private channel instead.

- One exact public URL per issue, no wildcard matching. The bot excludes the URL and its known successful redirects/playlist aliases from every export and source, removes matching internal station records, and prevents re-submission. A URL may be blocked even if it is absent or currently offline.
- **Entire station** also excludes matching normalized name/country and known source IDs when the submitted exact URL, name and country match an existing record; otherwise only the exact URL and known aliases are excluded. This conservative identity match may not identify every renamed/unknown alternate stream.
- A removal-specific GitHub Actions run is requested after the issue author's CAPTCHA has been verified. It regenerates the catalogue using the last verified snapshot minus excluded entries, without re-probing unrelated streams. It shares the full update's concurrency group, so an active generation can delay a removal. The next scheduled full run also checks CAPTCHA-verified pending forms.
- The blacklist is durable, encrypted and restored before each update. Only structured issue and processing metadata, requester account ID, reason category, station identity, stream URLs/aliases and prior manual station metadata are retained; the free-text claim and personal details are not copied. Reopening or editing an already processed removal issue will not change its recorded target.
- Removal updates only the current RadioDB catalogue; it does not delete broadcaster-hosted streams, third-party copies, caches, downloaded copies or historical Git objects. For erroneous removals use the recovery form below; do not open a station request to bypass the blacklist.

### Automatic copyright / DMCA reports

For each accepted request selecting **Copyright / DMCA**, the bot creates an English Markdown case report in [`dmca/`](dmca/) on the `main` branch (for example `dmca/issue-000123.md` for issue #123). The report is generated entirely in Python from the durable blacklist record, without ChatGPT, an external API, a model or API keys. It documents the original issue, station, country, dates, reason, requested/effective scope, processing outcome and limits of the administrative action. The original issue is linked; its free-text claim, personal details and excluded stream URLs are not copied.

Reports are committed after the updated catalogue and encrypted blacklist have been published and before the bot acknowledges the issues. If publishing reports fails, the workflow retries on a later update. Existing reports are preserved, and previous accepted copyright removals are backfilled when available; missing historical dates are marked as not recorded. Other removal categories and rejected issues do not produce a DMCA report.

## Private internal databases

The internal station collections and blacklist are stored as `internal/manual.tar.gz.enc`, `internal/providers.tar.gz.enc` (including TuneIn crawl state), and `internal/blacklist.tar.gz.enc` on the generated branch, with a SHA-256 manifest. The GZIP tar archive is encrypted using AES-256-GCM authenticated encryption with unique random salts/nonces and scrypt password derivation. A .tar.gz file alone does not provide password encryption. Encrypted files over 100,000,000 bytes are split into numbered parts of **100 MB maximum**, plus a final remainder. No plaintext database or password is committed.

The encrypted bytes and public output are publicly downloadable. This is not a private repository; the secret protects internal snapshots only. Keep the password in a password manager and backup securely. Do not change it without decrypting and re-encrypting the current snapshots, or the next run cannot restore state. The bot fails closed if a snapshot cannot be decrypted or verified.

## Setup and schedule (maintainer only)

1. In Repository Settings → Secrets and variables → Actions, create repository secret `RADIODB_DB_PASSWORD` with a unique random password of at least 20 characters. Do not send it in an issue or add it to Git.
2. Enable Actions, allow the workflow to write contents/issues where repository policy requires it, and enable Issues. The moderation workflow also requests Actions write access to dispatch verified removals; catalogue and release jobs keep their existing scoped permissions. For effective bot-only operation, do not grant other users write access; enable appropriate rulesets on the code branch if desired (allow the bot to write the data and moderation branches and add DMCA reports to main).
3. Open [Actions → RadioDB update](https://github.com/joaquinito2071-cloud/RadioDB/actions/workflows/update.yml) and click **Run workflow** if the initial push-triggered job has not started.
4. The cron schedule is `17 */2 * * *` (every two hours at minute 17, UTC). GitHub may delay runs and may disable dormant schedules. Concurrent updates are serialized; a run is bounded to 115 minutes. The generated data branch is replaced as a latest-only snapshot with a force-with-lease, never overwriting the code branch. No PR is accepted.

Local testing: Python 3.12+. Run `python -m pip install -r requirements.txt` and `python -m unittest discover -s tests -v`. To decrypt an archive locally, download its manifest and all parts, then use `python -m radiodb.archive restore ./internal ./state` with the password supplied privately as the environment variable. The restore command expects all three archives and verifies every part before decrypting. Existing pre-blacklist snapshots are migrated once to the new schema.

**Attribution:** Radio Browser metadata is public-domain according to its API documentation. TuneIn and individual broadcasters retain their respective rights. RadioDB is independent and unaffiliated. RadioDB links only publicly accessible, authorized streams; rights holders may request delisting with the removal form.
