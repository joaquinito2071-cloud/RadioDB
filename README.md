# RadioDB

**Languages:** English · [Español](docs/README.es.md) · [Français](docs/README.fr.md) · [Português](docs/README.pt.md) · [Italiano](docs/README.it.md) · [Deutsch](docs/README.de.md)

An automated, bot-only directory of public internet radio stations. RadioDB publishes **station metadata and links only**, not audio recordings. It checks every published HTTP(S) stream from the runner before including it.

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
- Worldwide M3U groups by English country name; the category variant uses the primary English category. Station names retain their original spelling. An original file over 100 MB is published only as GZIP (within GitHub's file limit).

## Sources and validation

- [Radio Browser](https://api.radio-browser.info/): requested endpoint `http://all.api.radio-browser.info/json/stations?limit=999999999`, using HTTPS for transport.
- [TuneIn OPML](https://opml.radiotime.com/Browse.ashx?id=r0): conservatively crawls public station links, not podcasts or paid streams. The default 600 requests per run, at most approximately 1/s, resume using an encrypted checkpoint; this is **incremental discovery**, not a guarantee of complete TuneIn coverage. Access failures or rate limits are not bypassed. Use this integration only where you have permission to access and redistribute the directory metadata; TuneIn is not an official supported public bulk-export API. Disable with repository variable `RADIODB_TUNEIN=false` if access is not authorized. You can reduce the request budget using `RADIODB_TUNEIN_BUDGET`.
- Manual requests are verified against Radio Browser and a TuneIn station-name search; if a source is unavailable, the request waits. Names matching exactly after normalization (and, where available, country) count as duplicates. This is a conservative heuristic, not a guarantee of identifying every alias.
- Bounded GET checks reject HTTP errors (including 403, 429 and 5xx), timeouts, empty/HTML responses, finite media downloads without ICY stream headers, private/internal IPs, credentials and common signed/expiring URLs. M3U/PLS and unencrypted HLS are followed with bounded redirects and playlist depth; HLS must expose media. Only a small sample is inspected in memory and immediately discarded. No DRM bypass, no recordings, no audio downloads in the catalogue.
- URLs deduplicate globally; one station may have multiple distinct stream URLs and appear in multiple categories. Every output contains only entries validated during that run. Validity depends on location and time; some working servers may block GitHub runners or be temporarily unavailable. Unchecked entries on a time-limited run are excluded and can return on a later pass.
- A successfully discovered provider catalogue may shrink if streams are unavailable. A failed Radio Browser request rechecks previously known entries. If no stations pass validation, publication aborts without replacing the prior snapshot.

## Station requests / bot-only

Open [a station request](https://github.com/joaquinito2071-cloud/RadioDB/issues/new/choose) if the radio is missing from both directories. Enter the official station name, an authorized public direct stream URL and country; add English categories, language and homepage if known. Do not post passwords or keys: issues are public. The next successful bot cycle replies and closes accepted/rejected requests. Requests blocked by an unavailable source remain open. Invalid links are never added. Pull requests are automatically closed without checking out or executing contribution code. Only the maintainer configures the bot; do not manually edit the generated branch.

## Private internal databases

Both internal station collections (manual and provider, including TuneIn crawl state) are stored as `internal/manual.tar.gz.enc` and `internal/providers.tar.gz.enc` on the generated branch, with a SHA-256 manifest. The GZIP tar archive is encrypted using AES-256-GCM authenticated encryption with unique random salts/nonces and scrypt password derivation. A .tar.gz file alone does not provide password encryption. Encrypted files over 100,000,000 bytes are split into numbered parts of **100 MB maximum**, plus a final remainder. No plaintext database or password is committed.

The encrypted bytes and public output are publicly downloadable. This is not a private repository; the secret protects internal snapshots only. Keep the password in a password manager and backup securely. Do not change it without decrypting and re-encrypting the current snapshots, or the next run cannot restore state. The bot fails closed if a snapshot cannot be decrypted or verified.

## Setup and schedule (maintainer only)

1. In Repository Settings → Secrets and variables → Actions, create repository secret `RADIODB_DB_PASSWORD` with a unique random password of at least 20 characters. Do not send it in an issue or add it to Git.
2. Enable Actions, allow the workflow to write contents/issues where repository policy requires it, and enable Issues. The workflow explicitly requests only these permissions. For effective bot-only operation, do not grant other users write access; enable appropriate rulesets on the code branch if desired (allow the bot to write the generated branch).
3. Open [Actions → RadioDB update](https://github.com/joaquinito2071-cloud/RadioDB/actions/workflows/update.yml) and click **Run workflow** if the initial push-triggered job has not started.
4. The cron schedule is `17 */2 * * *` (every two hours at minute 17, UTC). GitHub may delay runs and may disable dormant schedules. Concurrent updates are serialized; a run is bounded to 115 minutes. The generated data branch is replaced as a latest-only snapshot with a force-with-lease, never overwriting the code branch. No PR is accepted.

Local testing: Python 3.12+. Run `python -m pip install -r requirements.txt` and `python -m unittest discover -s tests -v`. To decrypt an archive locally, download its manifest and all parts, then use `python -m radiodb.archive restore ./internal ./state` with the password supplied privately as the environment variable. The restore command expects both archives and verifies every part before decrypting.

**Attribution:** Radio Browser metadata is public-domain according to its API documentation. TuneIn and individual broadcasters retain their respective rights. RadioDB is independent and unaffiliated. RadioDB links only publicly accessible, authorized streams; rights holders may request removal through the repository owner.
