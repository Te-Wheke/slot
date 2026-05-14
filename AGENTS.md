# Repository Guide

## Purpose
This repository is a baseline scaffold for a regulated online slot-game product.
It is designed to support certification-ready math, operator integration, replayable event ledgers, and compliance evidence generation.

## Working Rules
- Treat the internal event ledger as authoritative for game events.
- Treat operator systems as authoritative for custody, KYC, AML, sanctions, and player balance state.
- Treat blockchain as optional and non-authoritative unless a jurisdictional requirement says otherwise.
- Do not introduce assumptions about licensing, legality, custody, or token redemption that are not explicitly documented.
- Keep changes narrow and versioned; certified math, RNG, and replay behavior must remain deterministic.

## Repository Conventions
- Put package code under `src/slotgame/`.
- Put planning and evidence docs under `docs/`.
- Put versioned math configs under `config/`.
- Put prototype UI rendering helpers under `src/slotgame/ui/`.
- Put operator-integration contracts and fixtures under `src/slotgame/integration/` and `tests/fixtures/`.
- Put tests under `tests/`.
- Use ASCII-only content unless a file already requires otherwise.
- Prefer explicit types, immutable event records, and append-only patterns.

## Development Priorities
1. Preserve determinism in game math and replay.
2. Keep operator boundary contracts explicit.
3. Keep compliance and audit artifacts machine-readable.
4. Avoid coupling game logic to custody or licensing concerns.
