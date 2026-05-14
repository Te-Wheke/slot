from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Literal


JurisdictionCode = Literal["NZ", "AU", "EU", "RESTRICTED"]
CurrencyCode = Literal["NZD", "AUD", "EUR", "USD", "TOKEN"]
LedgerAuthority = Literal["game", "operator", "chain", "audit"]
SessionStatus = Literal["open", "restricted", "frozen", "closed"]


@dataclass(frozen=True, slots=True)
class OperatorRef:
    operator_id: str
    jurisdiction: JurisdictionCode


@dataclass(frozen=True, slots=True)
class PlayerRef:
    player_id: str
    operator_id: str
    jurisdiction: JurisdictionCode
    age_verified: bool = False
    self_excluded: bool = False


@dataclass(frozen=True, slots=True)
class GameConfig:
    game_id: str
    version: str
    rtp_target: Decimal
    volatility_profile: str
    max_bet: Decimal
    max_exposure: Decimal
    jackpot_contribution_rate: Decimal
    bonus_frequency_band: str
    release_hash: str


@dataclass(frozen=True, slots=True)
class RNGCommitment:
    commitment_id: str
    server_seed_hash: str
    client_seed: str
    nonce: int
    game_version: str


@dataclass(frozen=True, slots=True)
class SessionState:
    session_id: str
    player: PlayerRef
    operator: OperatorRef
    status: SessionStatus
    opened_at: datetime
    closed_at: datetime | None = None
    risk_level: str = "low"


@dataclass(frozen=True, slots=True)
class RoundState:
    round_id: str
    session_id: str
    wager: Decimal
    currency: CurrencyCode
    bet_lines: int
    bet_per_line: Decimal
    status: Literal["pending", "authorized", "resolved", "rejected"]
    payout: Decimal = Decimal("0")
    jackpot_contribution: Decimal = Decimal("0")


@dataclass(frozen=True, slots=True)
class JackpotPoolState:
    pool_id: str
    operator_id: str
    currency: CurrencyCode
    balance: Decimal
    contribution_rate: Decimal
    trigger_rule_version: str


@dataclass(frozen=True, slots=True)
class TournamentState:
    tournament_id: str
    operator_id: str
    status: Literal["scheduled", "live", "closed", "settled"]
    entry_fee: Decimal = Decimal("0")
    scoring_rule_version: str = "v1"


@dataclass(frozen=True, slots=True)
class RewardAccountState:
    reward_account_id: str
    player_id: str
    operator_id: str
    balance: Decimal = Decimal("0")
    reward_type: str = "non_cash"


@dataclass(frozen=True, slots=True)
class RiskSignal:
    signal_id: str
    player_id: str
    session_id: str
    severity: Literal["low", "medium", "high", "critical"]
    reason_code: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class LedgerRecord:
    ledger_seq: int
    event_type: str
    authority: LedgerAuthority
    payload: dict[str, object] = field(default_factory=dict)
    hash_prev: str = ""
    hash_self: str = ""
    signature: str = ""

