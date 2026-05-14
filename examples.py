from __future__ import annotations

from datetime import datetime, timezone


LEDGER_EVENT_EXAMPLES = [
    {
        "event_type": "session_opened",
        "event_id": "evt_0001",
        "session_id": "sess_1001",
        "round_id": None,
        "operator_id": "op_001",
        "jurisdiction_code": "NZ",
        "version": "game-1.0.0",
        "occurred_at": datetime(2026, 5, 13, tzinfo=timezone.utc).isoformat(),
        "payload": {
            "player_id": "player_42",
            "age_verified": True,
            "self_excluded": False,
            "limit_state": {"session": "enabled", "loss": "enabled"},
        },
        "hash_prev": "GENESIS",
    },
    {
        "event_type": "wager_authorized",
        "event_id": "evt_0002",
        "session_id": "sess_1001",
        "round_id": "rnd_2001",
        "operator_id": "op_001",
        "jurisdiction_code": "NZ",
        "version": "game-1.0.0",
        "occurred_at": datetime(2026, 5, 13, tzinfo=timezone.utc).isoformat(),
        "payload": {
            "wager": "2.00",
            "currency": "NZD",
            "reservation_ref": "res_abc123",
        },
        "hash_prev": "hash_evt_0001",
    },
    {
        "event_type": "round_resolved",
        "event_id": "evt_0003",
        "session_id": "sess_1001",
        "round_id": "rnd_2001",
        "operator_id": "op_001",
        "jurisdiction_code": "NZ",
        "version": "game-1.0.0",
        "occurred_at": datetime(2026, 5, 13, tzinfo=timezone.utc).isoformat(),
        "payload": {
            "symbols": [0, 3, 7],
            "payout": "0.00",
            "jackpot_contribution": "0.02",
            "proof_ref": "proof:rnd_2001",
        },
        "hash_prev": "hash_evt_0002",
    },
]

