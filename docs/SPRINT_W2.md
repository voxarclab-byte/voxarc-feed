# Sprint Week 2: Content depth (branch `sprint-w2-content`, cut from `sprint-w1-first-run`)

Nothing here is merged to `main` or the release branches, submitted to App Store Connect or Google Play, or published
to the live remote feed (`scripts/publish_feed.sh` was **not** run). The market-odds flag stays OFF. Colors unchanged.

## How content is made (as found)
- No server, no database, no LLM step in the app pipeline. `scripts/build_content.py` turns Voxarc Lab's sent
  LinkedIn posts (Buffer export) plus daily-pipeline `spec.json` files into a static `www/data/feed.json`, bundled in
  the app and mirrored to a public GitHub raw URL that installed apps poll and merge by id.
- Data model per briefing: id, published, kicker, title/titleMarkup, topics, primary, summary, body, stat, keyPoints,
  sources[], readMinutes, origin. 32 of 49 back-catalogue briefings had no source link.

## What changed
- `scripts/vxcontent.py` (new, pure functions, no network, no model cost): topic rules, **So what** generator,
  **prose deadline extractor**, **quality gate**, **data-card matching**.
- `scripts/ingest_primary.py` (new): official sources and open data -> `content/primary_items.json`,
  `content/datacards.json`. One request at a time, >= 1 s apart, descriptive User-Agent, no keys.
  - Federal Register API (live): 4 topic queries (critical minerals, BIS export controls, Arctic, AI rules), admin
    notices filtered out, relevance check, `comments_close_on` -> deadline, max 2 per topic, 5 total.
  - Canada Gazette Part I (live): weekly RSS -> latest 4 issues -> Proposed Regulations pages; comment deadline =
    publication date + "within N days"; excerpts plus link, no personal contact details copied.
  - Data cards (live): World Bank Pink Sheet nickel/copper/aluminum (CC BY 4.0), BIS final-rule counts from the
    Federal Register API (public domain), NSIDC Sea Ice Index v4 Arctic extent (free with citation).
- `scripts/build_content.py`: every briefing now gets `soWhat {changed, who, watch}`, `deadlines[]`; official items
  are merged with `primarySource {name, kind, terms}`; one `dataCard` per relevant recent briefing; then the quality
  gate runs and writes `content/quality_report.json`. Editorial overrides: `so_what` in a daily `spec.json`, or
  `content/overrides.json` -> `"so_what": {"<id>": {changed, who, watch}}`.
- New fields (all optional, old app versions ignore them):
  `soWhat`, `deadlines[{type: comment|consultation|funding|deadline|event|effective, label, date YYYY-MM-DD, url}]`,
  `primarySource`, `dataCard{id, kind, title, value, unit, change, series[], seriesLabel, asOf, asOfLabel, source, license, url}`.
- App (`www/js/app.js`, `www/css/app.css`): So what block on every card and in the reader; "Primary source" chip;
  "Deadline" chip (open comment/consultation/funding deadlines only, outlined when <= 14 days); "Upcoming deadlines"
  section on the Feed (All view) and the Daily Brief; Key dates in the reader; data cards with sparkline or bar chart,
  source and as-of date on every card, licence and source link in the reader. All remote values are escaped and
  validated (dates, numbers, https-only links). CSS uses only the existing color tokens.

## Quality gate (`vxcontent.quality_gate`)
Drops a briefing with: no https source link, fewer than 60 words, summary < 60 chars, title < 12 chars, placeholder
text, missing So what, bad date or bad deadline. Removes duplicates by id, by shared source URL (official items) and
by near-identical title (Jaccard >= 0.8), keeping the richer copy. The 32 back-catalogue posts without links are
grandfathered and listed in `content/quality_report.json` (decision for Ram: backfill links or drop them).

## Run
    python3 scripts/ingest_primary.py      # ~30 s, about 15 polite requests
    python3 scripts/build_content.py
    python3 tests/test_content.py          # pipeline unit tests (fixtures, no network)
    python3 tests/e2e.py                   # UI suite
    python3 tests/screens_w2.py            # screenshots

## Follow-ups (sources not yet wired)
EUR-Lex / Official Journal RSS (reachable, needs feed selection), Arctic Council news (reachable; check terms of use),
NRCan news via the Government of Canada news API (reachable, Atom), USGS and US DOE/State news (DOE RSS URL 404;
find current feeds), Grants.gov search API for funding calls (keyless), Regulations.gov (needs a free api.data.gov key),
USGS Mineral Commodity Summaries for lithium/cobalt/rare-earth prices (public domain, annual).
