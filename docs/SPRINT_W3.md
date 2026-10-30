# Sprint Week 3: content to 9/10

Branch `sprint-w3-content` (cut from `sprint-w2-content`). Not merged, not published: `publish_feed.sh` was not run
and the public feed mirror is unchanged until Ram confirms both store reviews have cleared.

## 1. Source links for the back catalogue (32 briefings that had no link)
- `content/source_backfill.json` holds 1-3 checked links per briefing (official source first). Each link was opened and
  matched to the claim it supports (`check: checked`). Two pages block automated fetches (Goldman Sachs, EIA chokepoints)
  and were confirmed through a search-engine copy (`checked-search`).
- **23 of 32 now have links. 9 were withdrawn** from the app (listed with reasons under `dropped`): their key figures were
  Voxarc Lab estimates, could not be sourced, or were contradicted by sources (US–Canada essay: SPR low and Brent–WTI claims).
- Body corrections (via `overrides.json` line edits) where the source disagreed with the post:
  Hormuz (EIA 2024 figures: ~20 mb/d, >1/4 of seaborne oil, ~1/5 of LNG; unsourced Iraq/Kuwait line removed),
  $2B compute strategy (SCIP is $705M within up to $1B public supercomputing, not $680M),
  $900M+ defence strategy (NRC's $900M+ covers aerospace, SMEs and quantum; quantum is $161M+ over five years).
- Quality gate is now strict for everything: no grandfathering. An item without an https source link is dropped.
  Result: 53 checked, 53 published, 0 without a link.

## 2. Hand-edited So what lines
`overrides.json → so_what`: 27 editorial lines (all 9 essay fallbacks plus generic ones such as "Who: Canada",
"Children", "Continuing non-compliance"). Every figure in them appears in the briefing or its source titles
(unit test `test_override_numbers_appear_in_body_or_sources`).

## 3. New keyless primary sources (scripts/ingest_primary.py)
| Source | What | Terms checked |
|---|---|---|
| EUR-Lex, Official Journal L-series RSS | Acts on raw materials, sanctions, dual-use, AI, trade (max 2) | Reuse for any purpose with acknowledgement (Decision 2011/833/EU) |
| NRCan news (GC news API) | Releases on minerals/mining/Arctic (max 2), lead paragraph + link | canada.ca: non-commercial reproduction with attribution; commercial needs permission |
| Grants.gov search2 / fetchOpportunity | Open funding calls on our topics (max 3); close dates feed Upcoming deadlines | US government data, no key; contact names/emails/phones never copied |
| USGS Mineral Commodity Summaries 2026 | Data cards: lithium, cobalt, rare earths (world production, top producer share, 5-year price) | Public domain |
| Arctic Council | Skipped: reuse terms not clearly stated | - |

## Tests
`python3 tests/test_content.py` (unit, offline fixtures) and `python3 tests/e2e.py` (Playwright, 4 viewports).
Screenshots: `python3 tests/screens_w3.py` → `/workspace/voxarc/app/sprint_w3/`.
