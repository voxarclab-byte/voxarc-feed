# Sprint Week 1: First-run wow (branch `sprint-w1-first-run`)

Base: `35e389c` (branch `widget`, iOS build 12 in App Review) merged with `41552e1` (branch `android-play`,
Android 1.0.0 (2) in Google review). Both share `e0e4502`; the merge was clean (one line in `www/js/app.js`).
No existing branch or tag was changed. Nothing here is submitted to App Store Connect or Play Console.

## What changed
- **First-run onboarding** (`renderOnboarding` and friends in `www/js/app.js`): polar intro with the value promise
  ("Policy signals for the North."), then 3 taps: topics (Arctic, AI policy, Critical minerals, Geoeconomics), regions,
  role. Skip always visible. Stored on the device only (`vx.onboarded`, `vx.profile`). Editable in Settings > Interests.
  Respects reduced motion. Widget, quick action and Spotlight launches skip it.
- **Your 3 signals**: top of the Feed, ranked by match to the user's choices, evidence (stat, sources, key points) and
  recency; each shows why it matched. Briefings older than 7 days start as read on first launch (no "49 unread").
- **Visual refresh** (`www/css/app.css`): type scale and 4 pt spacing tokens, refined cards, hero, tiles, tab bar
  indicator, press states, staggered entrance, sheet and toast motion, haptics on choices and completion.
  **Colors are unchanged**: the same black and orange hex values as the shipped app.
- **Loading and error states**: skeletons on launch and while the feed is built (no spinners); "Could not load
  briefings" with Retry instead of the misleading "No briefings found"; search empty state with suggestions; Saved
  empty states with a next step.
- **Accessibility**: no nested interactive controls in cards (headline button plus sibling action buttons); switches
  are named, focusable buttons; chips are tabs with `aria-selected`; tab bar has `aria-current`; focus moves into the
  reader and back; `:focus-visible` styles; `prefers-reduced-motion`.
- **Market odds badge** (`marketHTML`): behind `CFG.flags.marketOdds`, **OFF by default**, plus a separate
  `marketLinkOut` flag (also OFF). Shows probability, source (Kalshi or Polymarket), last-updated time, a "Market odds,
  not advice" label; hidden if no market, not a geopolitical briefing, older than 24 h or marked sensitive. Card badge is
  display-only; the reader can link out to the public market page when `marketLinkOut` is on, except where the device
  time zone is in Canada (both venues) or the US (Polymarket). No betting, accounts or affiliate links. Only mock data,
  kept in `tests/fixtures/markets.mock.json` (not bundled). No market API is called.

## Release gates for the badge (from first_run_spec.md, P1-9)
1. Written data licence or permission: Kalshi's Developer Agreement and Data Terms bar public display and commercial
   use of its data without consent; check Polymarket's terms the same way. A public, key-less endpoint is not a licence.
2. Canadian securities and advertising counsel review (CIRO limits, Polymarket's Ontario and other provincial bans).
3. Re-check Apple 5.3 and Google Play real-money gambling policy, and the age-rating questionnaires.

## Tests
`python3 tests/e2e.py` (headless Chromium, iPhone 6.9/6.5/SE, iPad portrait and landscape, online and offline).
Existing suites now start as a returning user (onboarding done) via an init script; new suites cover onboarding,
accessibility, loading/error states and the badge flag.
