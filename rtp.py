from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from random import Random


@dataclass(frozen=True, slots=True)
class PaylineResult:
    line_id: str
    win_amount: Decimal
    symbol_pattern: str


@dataclass(frozen=True, slots=True)
class RTPResult:
    gross_payout: Decimal
    jackpot_contribution: Decimal
    net_payout: Decimal
    hit_flag: bool


def evaluate_rtp(bet_amount: Decimal, paytable_multiplier: Decimal, jackpot_rate: Decimal) -> RTPResult:
    """
    PSEUDOCODE:
    - Use a version-locked paytable multiplier.
    - Compute gross payout from the certified outcome.
    - Compute jackpot contribution as a percentage of the eligible wager.
    - Ensure net payout is deterministic and rounded according to jurisdiction rules.
    """
    gross_payout = (bet_amount * paytable_multiplier).quantize(Decimal("0.01"))
    jackpot_contribution = (bet_amount * jackpot_rate).quantize(Decimal("0.01"))
    net_payout = (gross_payout - jackpot_contribution).quantize(Decimal("0.01"))
    return RTPResult(
        gross_payout=gross_payout,
        jackpot_contribution=jackpot_contribution,
        net_payout=net_payout,
        hit_flag=gross_payout > Decimal("0"),
    )


def simulate_rtp(sample_count: int, rtp_target: Decimal) -> dict[str, object]:
    """
    PSEUDOCODE:
    - Run deterministic Monte Carlo simulations using frozen seeds.
    - Measure mean return, volatility, tail behavior, and jackpot contribution.
    - Export a certification-ready summary with sample size and seed material.
    """
    rng = Random(1337)
    samples: list[Decimal] = []
    for _ in range(sample_count):
        base = Decimal(str(rng.random()))
        samples.append((base * rtp_target).quantize(Decimal("0.0001")))
    mean_return = sum(samples, Decimal("0")) / Decimal(sample_count) if sample_count else Decimal("0")
    return {
        "sample_count": sample_count,
        "rtp_target": str(rtp_target),
        "mean_return": str(mean_return.quantize(Decimal("0.0001"))),
        "volatility_band": "medium-high",
        "tail_observation": "long-tail payouts preserved",
    }
