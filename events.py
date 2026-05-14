from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Any


EventType = Literal[
    "session_opened",
    "session_restricted",
    "session_frozen",
    "session_closed",
    "wager_authorized",
    "wager_declined",
    "rng_seed_committed",
    "rng_seed_revealed",
    "round_resolved",
    "payout_authorized",
    "payout_rejected",
    "jackpot_contributed",
    "jackpot_hit",
    "tournament_entry_confirmed",
    "tournament_score_posted",
    "reward_accrued",
    "reward_redeemed",
    "risk_signal_raised",
    "reversal_posted",
    "reconciliation_batch_closed",
    "audit_bundle_signed",
]


@dataclass(frozen=True, slots=True)
class EventEnvelope:
    event_id: str
    event_type: EventType
    occurred_at: datetime
    session_id: str
    operator_id: str
    jurisdiction: str
    version: str
    payload: dict[str, Any] = field(default_factory=dict)
    hash_prev: str = ""
    hash_self: str = ""
    signature: str = ""


@dataclass(frozen=True, slots=True)
class WagerAuthorized:
    round_id: str
    wager: str
    currency: str
    operator_balance_ref: str


@dataclass(frozen=True, slots=True)
class RoundResolved:
    round_id: str
    outcome_vector: list[int]
    payout: str
    jackpot_contribution: str


@dataclass(frozen=True, slots=True)
class JackpotContributed:
    pool_id: str
    round_id: str
    amount: str


@dataclass(frozen=True, slots=True)
class RiskSignalRaised:
    signal_id: str
    reason_code: str
    severity: str

