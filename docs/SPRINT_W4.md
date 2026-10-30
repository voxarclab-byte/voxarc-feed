# Sprint Week 4: topic desks

Branch `sprint-w4-topics` (cut from `sprint-w3-content` at `b98b17d`). Committed locally only: not pushed, not merged,
not submitted to App Store Connect or Google Play, and `scripts/publish_feed.sh` was **not** run. Colors unchanged:
the Week 4 CSS block uses only the existing tokens (unit test `test_week4_css_adds_no_colors`).

## What changed
### 1. Desk header (title, focus line, freshness)
Each topic page is now a desk: title, one factual focus line, and a freshness line computed on the device from the real
`published` times of that desk's items (future-dated items ignored).

| Desk | Focus line |
|---|---|
| Arctic | Sovereignty, shipping and subsea infrastructure |
| AI policy | Compute, export controls and AI regulation |
| Critical minerals | Supply, prices, stockpiles and processing |
| Geoeconomics | Sanctions, trade controls, energy and chokepoints |

Freshness reads `N new this week · updated 2h ago` (or `Nothing new this week · updated Oct 20` once the newest item
is more than 6 days old). It replaces the old `N briefings` count in the header; the count moves to the list heading
("17 on this desk"). The For you view shows the same freshness line next to "Latest signals".

### 2. Desk data card instead of a repeated story number
The big hero card that repeated the first briefing's number is gone on desks. Each desk now leads with its Week 2/3
official data card, with source, as-of date, licence, chart and an "Open the data source" link:

| Desk | Card(s) | Source |
|---|---|---|
| Arctic | Arctic sea-ice extent (daily, 30-day series) | NSIDC Sea Ice Index v4 |
| Critical minerals | Copper, nickel, aluminum monthly prices (3 rows) | World Bank Pink Sheet, CC BY 4.0 |
| AI policy | US export-control final rules (BIS), monthly bars | Federal Register API, public domain |
| Geoeconomics | Same BIS export-control card | Federal Register API, public domain |

- Note: Week 2 has no Arctic *shipping-traffic* card. The real Arctic card is NSIDC sea-ice extent, labelled as such,
  with one context line ("Sea-ice cover sets the length of the Arctic shipping season"). No shipping numbers were invented.
- Geoeconomics reuses the BIS card (export controls are a trade-security tool), so it duplicates the AI policy hero.
- Context lines under each card contain no figures; every number comes from the source.
- Pipeline: `vxcontent.DESK_CARDS` + `desk_cards()` publish the validated cards as a new optional top-level
  `dataCards` array in `feed.json` (each card lists its `desks`). Cards without a title, value, source, as-of date or an
  https link are dropped, so a desk with no real card shows no hero. Values are copied verbatim from
  `content/datacards.json` (unit test). Older remote feeds without `dataCards` fall back to the cards already attached
  to briefings; older app versions ignore the new key.
- For you keeps its lead story card, but when that story is already one of "Your 3 signals" its cover no longer repeats the number.

### 3. Follow topics (first run, For you, Settings)
- First run is lighter: the intro, then one "Follow your topics" screen with all four topics **on by default**, each
  with its focus line and "N new this week". CTA reads "Follow all topics" / "Follow 2 topics". **Skip** stays at the
  top right and follows all four. Turning every topic off also follows all four. No sign-in, account or email.
- The Week 1 regions and role steps moved out of the first run into Settings > Regions and role (optional).
- Choices are stored on the device only (`vx.follow` in Preferences/localStorage). Week 1 `vx.profile.topics` carry over.
- "All" is renamed **For you** and shows only followed topics: briefings, Your 3 signals, Upcoming deadlines and the
  Daily Brief tiles. Following all four shows everything. Search still looks across every topic, and every desk stays
  one tap away in the topic row. A "Following ... · Edit topics" line on For you links to Settings.
- Settings > Your feed > **Topics you follow** opens a screen with a switch per topic (focus line, briefing count, new
  this week). The last topic cannot be switched off; "Follow all topics" restores all four.

### 4. Topic chips
Each chip has a small line icon (the Week 1 topic icons, star for For you) drawn with `currentColor`. The row extends
past the screen edge and fades on the side that has more chips (mask using the existing `--bg` token), so it reads as
scrollable; the fade flips when scrolled to the end. The row keeps its scroll position across renders and scrolls the
active chip into view. On iPad the side reader follows the selected desk's lead briefing.

## Store review and privacy
- No new permissions, plugins, SDKs or native code; `package.json`, `capacitor.config.json`, iOS and Android projects untouched.
- No new network calls: the app still fetches only the bundled `data/feed.json` and the existing public feed URL
  (unit test counts the `fetch(` calls). No analytics, tracking or identifiers.
- Topic choices never leave the device. No new data collection, so the App Store privacy labels ("Data Not Collected")
  and the Play Data safety form stay as they are.
- Store metadata: nothing required for policy compliance (description, keywords, privacy answers stay valid). When
  this branch ships, two small updates are recommended: (1) the App Review notes say the app "opens directly to the
  feed"; since Week 1 a first launch shows a short skippable intro and topic picker, so add "On first launch tap Skip
  (or Follow all topics) to reach the feed"; (2) the current `02_topic_arctic` screenshots show the old topic page and
  could be refreshed to the desk design. Neither blocks review.

## Tests
- `python3 tests/test_content.py`: 61 unit tests (51 before + 10 `TopicDesks`).
- `python3 tests/e2e.py`: 1138 passed, 0 failed (706 before). The Week 1 onboarding checks were rewritten for the new
  first run (same coverage plus follow-topic checks) and a Week 4 block covers desks, freshness, desk cards, chip
  icons and overflow, For you filtering, the Settings topics screen, remote/hostile desk cards, offline cache and fallback.
- Screenshots: `python3 tests/screens_w4.py` -> `/workspace/voxarc/app/sprint_w4_topics/` (393x852 at 3x, same method as Week 3).

## Follow-ups
- A real Arctic shipping indicator (for example Northern Sea Route Administration transit permits or Canadian
  Coast Guard / NORDREG traffic) would be a better Arctic hero than sea ice once its reuse terms are checked.
- A geoeconomics-specific indicator (for example EU gas storage from AGSI+, needs a free key; or OFAC sanctions list
  changes) would remove the duplicate BIS card on that desk.
- Topic label is still "Geoeconomics" (the brief said "Geopolitics"); renaming is a one-line change if Ram prefers it.
