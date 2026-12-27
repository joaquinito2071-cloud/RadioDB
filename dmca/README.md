# Copyright / DMCA case reports

RadioDB publishes one English Markdown administrative report per accepted
copyright removal request:

- File name: `issue-000123.md` for issue #123 (minimum six digits).
- Source: the accepted removal record in the published encrypted blacklist.
- Generation: the built-in Python module `radiodb.dmca`; no external AI or API key.
- Publication: the update workflow commits new reports here on `main` after
  publishing the updated catalogue and before acknowledging the issue.
- Existing reports are not rewritten on subsequent updates. Earlier accepted
  copyright removals are backfilled where the blacklist record is available;
  unknown dates are explicitly marked as such.

Reports omit blocked stream URLs, private technical identifiers and free-text
claims. Each links to its original issue. They document catalogue delisting,
not a verified legal determination or a formal DMCA notice.

[Open a removal request](https://github.com/joaquinito2071-cloud/RadioDB/issues/new?template=removal.yml)

Approved copyright-case recoveries are documented separately as
`recovery-000123.md` (where 123 is the recovery issue number). The original
removal report is preserved. Recovery requires the issue owner's CAPTCHA,
explicit repository-owner approval, a working public stream, and no
conflicting active exclusion.
