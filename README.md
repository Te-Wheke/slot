# Slot Game Baseline Scaffold

This repository contains developer-ready scaffolding for a regulated, crypto-compatible online slot game product.

## What is included
- Repository structure
- Domain models
- Event schemas
- Service interfaces
- API contracts
- Database schema
- RNG pseudocode
- RTP engine pseudocode
- Slot loop pseudocode
- Ledger event examples
- Certification-grade math manifest loading
- Simulation report export
- Playable prototype UI rendering
- Signed operator request/response contracts
- Deterministic operator audit bundle export
- Test plan
- Certification artifact checklist
- First implementation sprint backlog

## Boundary rules
- The game provider owns gameplay, math, RNG integrity, replay evidence, and audit artifacts.
- The operator owns player accounts, custody, KYC, AML, sanctions, treasury, and regulatory filings.
- Blockchain is optional and non-authoritative by default.

## Notes
This scaffold is intentionally implementation-oriented but not yet a full runtime.
It is structured so the next step can be turning the contracts into executable services and verified tests.

## Local commands
```bash
PYTHONPATH=src python3 -m slotgame.cli export-math --config config/slot_math.default.json
PYTHONPATH=src python3 -m slotgame.cli simulate-rtp --sample-count 1000 --rtp-target 0.96 --config config/slot_math.default.json
PYTHONPATH=src python3 -m slotgame.cli verify-replay --session-id sess --round-id rnd --operator-id op --jurisdiction NZ --wager 1.00 --client-seed x --nonce 2 --server-seed-hex 61 --config config/slot_math.default.json
PYTHONPATH=src python3 -m slotgame.cli serve-ui --output-dir demo-ui
PYTHONPATH=src python3 -m slotgame.cli render-ui --session-id sess --round-id rnd --operator-id op --jurisdiction NZ --wager 1.00 --client-seed x --nonce 2 --server-seed-hex 61 --config config/slot_math.default.json --output demo-ui/demo.html
PYTHONPATH=src python3 -m slotgame.cli export-audit-bundle --session-id sess-op --round-id rnd-op --operator-id op-001 --player-id player-42 --jurisdiction NZ --wager 1.00 --client-seed x --nonce 2 --server-seed-hex 61 --config config/slot_math.default.json --output demo-ui/operator-bundle.json
```

## Showcase UI workflow
1. Run `PYTHONPATH=src python3 -m slotgame.cli serve-ui --output-dir demo-ui`
2. The command prints the exact URL and tries to open it automatically when a browser helper is available
3. The default browser URL is `http://localhost:8080/demo.html`
4. Use the `Spin` button to replay the embedded deterministic result with browser-only animation, telemetry, and sound
5. The command writes `demo-ui/demo.html` and `demo-ui/assets/slotgame-ui.css` plus `demo-ui/assets/slotgame-ui.js`
6. If you do not want auto-open, pass `--no-open-browser`
7. On Termux, the command prefers `termux-open-url` when available

## Replay verification example
```python
from decimal import Decimal
from slotgame.game.engine import SpinRequest, resolve_spin, verify_spin_replay
from slotgame.math.manifest import load_math_manifest

manifest = load_math_manifest("config/slot_math.default.json")
request = SpinRequest(
    session_id="sess",
    round_id="rnd",
    operator_id="op",
    jurisdiction="NZ",
    wager=Decimal("1.00"),
    client_seed="x",
    nonce=2,
    server_seed=b"a",
)
result = resolve_spin(request, math_manifest=manifest)
assert verify_spin_replay(request, result, math_manifest=manifest)
```

## Certification export example
```bash
PYTHONPATH=src python3 -m slotgame.cli export-math --config config/slot_math.default.json > demo-ui/math_manifest.json
PYTHONPATH=src python3 -m slotgame.cli simulate-rtp --sample-count 1000 --rtp-target 0.96 --config config/slot_math.default.json > demo-ui/simulation_report.json
PYTHONPATH=src python3 -m slotgame.cli export-audit-bundle --session-id sess-op --round-id rnd-op --operator-id op-001 --player-id player-42 --jurisdiction NZ --wager 1.00 --client-seed x --nonce 2 --server-seed-hex 61 --config config/slot_math.default.json > demo-ui/operator_bundle.json
```

## UI preview example
The showcase UI is rendered by `slotgame.ui.render.render_prototype_page()` from an already-resolved `SpinResult`.
It does not change game outcomes, ledger state, or replay verification.
The `Spin` button replays the same backend result with browser-only motion and audio after user interaction.
