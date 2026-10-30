# Voxarc Feed content

The app is a bundled, native Capacitor app. The UI lives in `www/`; no remote web page is loaded.

## Source
Voxarc Lab's own published LinkedIn posts (Buffer account, status "sent"), exported to `content/linkedin_posts.json`.
Posts that came from the daily content pipeline (`/workspace/voxarc/daily/<slug>/`) are enriched with their spec:
headline, key figure, "at a glance" points and source links. `content/overrides.json` holds editorial headlines for
older posts, the list of excluded promo/teaser posts, line edits that remove "deck attached"-style teaser lines,
and source URLs known to be dead.

## Official sources and data (Week 2)
`scripts/ingest_primary.py` adds Federal Register and Canada Gazette items and data cards (World Bank Pink Sheet,
BIS rule counts, NSIDC sea ice). `build_content.py` adds a So what block and deadlines to every briefing and runs the
quality gate (`content/quality_report.json`). See `docs/SPRINT_W2.md`.

## Build and ship
0. `python3 scripts/ingest_primary.py` refreshes official items and data cards.
1. Export sent posts from Buffer into `content/linkedin_posts.json` (fields: id, sentAt, text).
2. `python3 scripts/build_content.py` writes `www/data/feed.json` (bundled with the app, works offline).
3. `scripts/publish_feed.sh` pushes the same file to the public `voxarc-daily-media` repo. Installed apps fetch it
   on launch, resume, reconnect and pull-to-refresh, merge new briefings and cache them on the device.
   If it is unreachable or invalid, the app keeps its bundled and cached briefings.
4. `scripts/vendor_capacitor.sh` copies the Capacitor runtime and plugin JS into `www/js/vendor/` after plugin upgrades.
5. `python3 tests/e2e.py` runs the UI test suite (iPhone and iPad sizes, online and airplane mode).

## Account
Reading needs no account. The optional Voxarc Lab account (sign-in, profile, delete account) opens in the in-app
browser from Settings.
