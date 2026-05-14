from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, getcontext
from hashlib import sha256
from math import sqrt
from pathlib import Path
from typing import Any
import json
from collections import Counter

from slotgame.game.engine import SpinRequest, resolve_spin
from slotgame.math.manifest import MathManifest
from slotgame.math.serialization import canonical_json, deterministic_hash


getcontext().prec = 28


@dataclass(frozen=True, slots=True)
class CIReport:
    confidence_level: Decimal
    lower: Decimal
    upper: Decimal


@dataclass(frozen=True, slots=True)
class SimulationReport:
    report_version: str
    math_hash: str
    total_spins: int
    rtp_achieved: Decimal
    confidence_interval: CIReport
    volatility: Decimal
    standard_deviation: Decimal
    max_exposure: Decimal
    max_payout: Decimal
    hit_frequency: Decimal
    jackpot_hit_frequency: Decimal
    bonus_frequency: Decimal
    symbol_frequency: dict[str, int]
    replay_seed_references: list[dict[str, Any]]
    sample_payouts: list[Decimal]
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "report_version": self.report_version,
            "math_hash": self.math_hash,
            "total_spins": self.total_spins,
            "rtp_achieved": str(self.rtp_achieved),
            "confidence_interval": {
                "confidence_level": str(self.confidence_interval.confidence_level),
                "lower": str(self.confidence_interval.lower),
                "upper": str(self.confidence_interval.upper),
            },
            "volatility": str(self.volatility),
            "standard_deviation": str(self.standard_deviation),
            "max_exposure": str(self.max_exposure),
            "max_payout": str(self.max_payout),
            "hit_frequency": str(self.hit_frequency),
            "jackpot_hit_frequency": str(self.jackpot_hit_frequency),
            "bonus_frequency": str(self.bonus_frequency),
            "symbol_frequency": dict(sorted(self.symbol_frequency.items())),
            "replay_seed_references": self.replay_seed_references,
            "sample_payouts": [str(value) for value in self.sample_payouts],
            "metadata": self.metadata,
        }


def _z_value(confidence_level: Decimal) -> Decimal:
    if confidence_level >= Decimal("0.99"):
        return Decimal("2.576")
    if confidence_level >= Decimal("0.95"):
        return Decimal("1.96")
    if confidence_level >= Decimal("0.90"):
        return Decimal("1.645")
    return Decimal("1.0")


def _mean(values: list[Decimal]) -> Decimal:
    if not values:
        return Decimal("0")
    return sum(values, Decimal("0")) / Decimal(len(values))


def _std_dev(values: list[Decimal], mean: Decimal) -> Decimal:
    if len(values) < 2:
        return Decimal("0")
    variance = sum((value - mean) ** 2 for value in values) / Decimal(len(values))
    return variance.sqrt() if hasattr(variance, "sqrt") else Decimal(str(sqrt(float(variance))))


def _as_decimal(value: Decimal | str | float | int) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _simulate_one(manifest: MathManifest, index: int, wager: Decimal) -> tuple[SpinRequest, Any]:
    server_seed = sha256(f"{manifest.math_hash}|server|{index}".encode("utf-8")).digest()
    client_seed = sha256(f"{manifest.math_hash}|client|{index}".encode("utf-8")).hexdigest()[:16]
    request = SpinRequest(
        session_id=f"sim-{index}",
        round_id=f"sim-round-{index}",
        operator_id="sim-operator",
        jurisdiction="NZ",
        wager=wager,
        client_seed=client_seed,
        nonce=index,
        server_seed=server_seed,
        game_version="slot-core-1.0.0",
    )
    result = resolve_spin(
        request,
        reel_set=manifest.reel_set,
        paylines=manifest.paylines,
        paytable=manifest.paytable,
        ledger=None,
        math_manifest=manifest,
    )
    return request, result


def build_simulation_report(
    manifest: MathManifest,
    *,
    total_spins: int = 1000,
    wager: Decimal = Decimal("1.00"),
) -> SimulationReport:
    if total_spins <= 0:
        raise ValueError("total_spins must be positive")

    payouts: list[Decimal] = []
    bonus_hits = 0
    jackpot_hits = 0
    symbol_counter: Counter[str] = Counter()
    replay_refs: list[dict[str, Any]] = []

    for index in range(total_spins):
        request, result = _simulate_one(manifest, index, wager)
        payouts.append(result.payout)
        bonus_hits += 1 if result.proof.get("bonus_triggered") else 0
        jackpot_hits += 1 if result.proof.get("jackpot_hit") else 0
        for row in result.grid:
            symbol_counter.update(row)
        replay_refs.append(
            {
                "round_id": result.round_id,
                "nonce": request.nonce,
                "client_seed": request.client_seed,
                "server_seed_ref": sha256(request.server_seed).hexdigest(),
            }
        )

    mean_payout = _mean(payouts)
    rtp_achieved = (mean_payout / wager).quantize(Decimal("0.0001")) if wager else Decimal("0")
    std_dev = _std_dev(payouts, mean_payout).quantize(Decimal("0.0001"))
    volatility = (std_dev / wager).quantize(Decimal("0.0001")) if wager else Decimal("0")
    z = _z_value(manifest.rtp.confidence_level)
    ci_half_width = (z * (std_dev / Decimal(total_spins).sqrt() if total_spins > 0 else Decimal("0"))).quantize(Decimal("0.0001"))
    ci = CIReport(
        confidence_level=manifest.rtp.confidence_level,
        lower=(rtp_achieved - ci_half_width).quantize(Decimal("0.0001")),
        upper=(rtp_achieved + ci_half_width).quantize(Decimal("0.0001")),
    )

    max_line_multiplier = max((entry.multiplier for entry in manifest.paytable.entries), default=Decimal("0"))
    max_exposure = (
        (wager * max_line_multiplier * Decimal(str(len(manifest.paylines)))).quantize(Decimal("0.01"))
        + manifest.jackpot.max_payout
        + manifest.bonus.max_bonus_payout
    ).quantize(Decimal("0.01"))
    max_payout = max(payouts, default=Decimal("0")).quantize(Decimal("0.01"))
    hit_frequency = (Decimal(sum(1 for payout in payouts if payout > 0)) / Decimal(total_spins)).quantize(Decimal("0.0001"))
    jackpot_hit_frequency = (Decimal(jackpot_hits) / Decimal(total_spins)).quantize(Decimal("0.0001"))
    bonus_frequency = (Decimal(bonus_hits) / Decimal(total_spins)).quantize(Decimal("0.0001"))

    metadata = {
        "wager": str(wager),
        "confidence_level": str(manifest.rtp.confidence_level),
        "reel_count": manifest.reel_config.reel_count,
        "visible_rows": manifest.reel_config.visible_rows,
        "payline_count": len(manifest.paylines),
    }

    return SimulationReport(
        report_version="simulation-report-1.0.0",
        math_hash=manifest.math_hash,
        total_spins=total_spins,
        rtp_achieved=rtp_achieved,
        confidence_interval=ci,
        volatility=volatility,
        standard_deviation=std_dev,
        max_exposure=max_exposure,
        max_payout=max_payout,
        hit_frequency=hit_frequency,
        jackpot_hit_frequency=jackpot_hit_frequency,
        bonus_frequency=bonus_frequency,
        symbol_frequency=dict(symbol_counter),
        replay_seed_references=replay_refs,
        sample_payouts=payouts,
        metadata=metadata,
    )


def validate_simulation_report(report: SimulationReport | dict[str, Any]) -> None:
    data = report.to_dict() if isinstance(report, SimulationReport) else report
    required_fields = {
        "report_version",
        "math_hash",
        "total_spins",
        "rtp_achieved",
        "confidence_interval",
        "volatility",
        "standard_deviation",
        "max_exposure",
        "max_payout",
        "hit_frequency",
        "jackpot_hit_frequency",
        "bonus_frequency",
        "symbol_frequency",
        "replay_seed_references",
        "metadata",
    }
    missing = required_fields.difference(data)
    if missing:
        raise ValueError(f"simulation report missing fields: {sorted(missing)}")


def export_simulation_report(report: SimulationReport, path: str | Path | None = None) -> str:
    payload = report.to_dict()
    report_json = canonical_json(payload)
    if path is not None:
        Path(path).write_text(report_json + "\n", encoding="utf-8")
    return report_json


def export_report_hash(report: SimulationReport) -> str:
    return deterministic_hash(report.to_dict())
