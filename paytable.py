from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class PaytableEntry:
    symbol: str
    count: int
    multiplier: Decimal


@dataclass(frozen=True, slots=True)
class PaytableConfig:
    version: str
    entries: tuple[PaytableEntry, ...]
    jackpot_contribution_rate: Decimal
    rows: int = 3
    min_match_count: int = 3
    bonus_payouts: dict[str, Decimal] = field(default_factory=dict)
    multiplier_config: dict[str, Decimal] = field(default_factory=dict)
    payout_by_symbol_and_count: dict[str, dict[int, Decimal]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        mapping: dict[str, dict[int, Decimal]] = {}
        for entry in self.entries:
            mapping.setdefault(entry.symbol, {})[entry.count] = entry.multiplier
        object.__setattr__(self, "payout_by_symbol_and_count", mapping)
        object.__setattr__(self, "bonus_payouts", MappingProxyType(dict(self.bonus_payouts)))
        object.__setattr__(self, "multiplier_config", MappingProxyType(dict(self.multiplier_config)))

    def payout_multiplier(self, symbol: str, count: int) -> Decimal:
        return self.payout_by_symbol_and_count.get(symbol, {}).get(count, Decimal("0"))


DEFAULT_PAYTABLE = PaytableConfig(
    version="paytable-1.0.0",
    jackpot_contribution_rate=Decimal("0.02"),
    entries=(
        PaytableEntry(symbol="CHERRY", count=3, multiplier=Decimal("5")),
        PaytableEntry(symbol="LEMON", count=3, multiplier=Decimal("8")),
        PaytableEntry(symbol="PLUM", count=3, multiplier=Decimal("12")),
        PaytableEntry(symbol="BELL", count=3, multiplier=Decimal("20")),
        PaytableEntry(symbol="SEVEN", count=3, multiplier=Decimal("50")),
    ),
    bonus_payouts={"free_spin": Decimal("2.00")},
    multiplier_config={"wild": Decimal("2.00")},
)
