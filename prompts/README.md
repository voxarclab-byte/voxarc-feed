# Voxarc Prompt Stack v4

## Supplied / on disk
- `ingestion_engine_v4.txt` — PART A. Body is text-identical to v3 Part A.
- `policy_copilot_v4.txt` — PART B. Grounded copilot; 4 sections (ACTION DIRECTIVE, MATERIAL AND VOLUME DELTA, MITIGATION PATHWAYS, SOURCES) + private desk actions. Body matches prior v3 Part B text available in-repo.
- `ingestion_engine_v3.txt` / `policy_copilot_v3.txt` — retained prior copies.

## Part C (code)
- `scripts/validate_v3.py` stamps `PROMPT_VERSION=v4` and enforces Part A gates (tier 4 market share excerpt, translation confidence cap, identifier/excerpt grounding, gazette honesty, human review for tier 3/4 or LOW).

## Parts D–E (product) — staged
Ship order (from stack): validation/cards/private actions first; public comments / citation / follow only after server-side checks and enough analysts.
**This release does not enable public social** (comment/repost/follow/be-followed). Private Note, Watch, Forward, Flag, dossier, Ask, offline-saved content remain. Gaps for full Part C social server enforcement (visibility audit, stealth hide, bilateral block, per-capability opt-in confirmations) are reported honestly — not stubbed as working UI.

Config assumption from stack framing: DEFAULT_VISIBILITY = STEALTH / private-by-default.
