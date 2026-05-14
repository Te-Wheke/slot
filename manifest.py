from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from slotgame.game.paylines import Payline, DEFAULT_PAYLINES
from slotgame.game.paytable import DEFAULT_PAYTABLE, PaytableConfig
from slotgame.game.reels import DEFAULT_REEL_SET, ReelSet
from slotgame.math.config import (
    BonusConfig,
    FeatureConfig,
    JackpotConfig,
    MathConfig,
    PaylineConfig,
    RTPConfig,
    ReelConfig,
    ReelStripConfig,
    VolatilityConfig,
    load_math_config,
    math_config_to_dict,
    paylines_from_config,
    paytable_from_config,
    reel_set_from_config,
    validate_math_config,
)
from slotgame.math.serialization import deterministic_hash, canonical_json


@dataclass(frozen=True, slots=True)
class MathManifest:
    version: str
    reel_config: ReelConfig
    payline_config: PaylineConfig
    paytable: PaytableConfig
    jackpot: JackpotConfig
    volatility: VolatilityConfig
    rtp: RTPConfig
    features: FeatureConfig
    bonus: BonusConfig
    math_hash: str = field(init=False)

    def __post_init__(self) -> None:
        payload = math_manifest_payload(self)
        object.__setattr__(self, "math_hash", deterministic_hash(payload))

    @property
    def reel_set(self) -> ReelSet:
        return reel_set_from_config(self.reel_config)

    @property
    def paylines(self) -> tuple[Payline, ...]:
        return paylines_from_config(self.payline_config)

    @property
    def rows(self) -> int:
        return self.reel_config.visible_rows

    def to_dict(self) -> dict[str, Any]:
        return math_manifest_to_dict(self)

    def to_json(self) -> str:
        return canonical_json(self.to_dict())


def math_manifest_to_dict(manifest: MathManifest) -> dict[str, Any]:
    payload = math_manifest_payload(manifest)
    payload["math_hash"] = manifest.math_hash
    return payload


def math_manifest_payload(manifest: MathManifest) -> dict[str, Any]:
    base_config = MathConfig(
        reel_config=manifest.reel_config,
        payline_config=manifest.payline_config,
        paytable=manifest.paytable,
        jackpot=manifest.jackpot,
        volatility=manifest.volatility,
        rtp=manifest.rtp,
        features=manifest.features,
        bonus=manifest.bonus,
    )
    config_dict = math_config_to_dict(base_config)
    return {
        "version": manifest.version,
        "reels": config_dict["reels"],
        "paylines": config_dict["paylines"],
        "paytable": config_dict["paytable"],
        "jackpot": config_dict["jackpot"],
        "volatility": config_dict["volatility"],
        "rtp": config_dict["rtp"],
        "features": config_dict["features"],
        "bonus": config_dict["bonus"],
    }


def load_math_manifest(path: str | Path) -> MathManifest:
    config = load_math_config(path)
    validate_math_config(config)
    return MathManifest(
        version="math-manifest-1.0.0",
        reel_config=config.reel_config,
        payline_config=config.payline_config,
        paytable=paytable_from_config(config.paytable),
        jackpot=config.jackpot,
        volatility=config.volatility,
        rtp=config.rtp,
        features=config.features,
        bonus=config.bonus,
    )


def default_math_manifest() -> MathManifest:
    return MathManifest(
        version="math-manifest-1.0.0",
        reel_config=ReelConfig(
            version="reels-1.0.0",
            reel_count=DEFAULT_REEL_SET.reel_count,
            visible_rows=DEFAULT_PAYTABLE.rows,
            strips=tuple(
                ReelStripConfig(reel_id=reel.reel_id, stops=tuple(reel.stops))
                for reel in DEFAULT_REEL_SET.reels
            ),
        ),
        payline_config=PaylineConfig(version="paylines-1.0.0", lines=DEFAULT_PAYLINES),
        paytable=DEFAULT_PAYTABLE,
        jackpot=JackpotConfig(version="jackpot-1.0.0", contribution_rate=Decimal("0.02"), local_pool_cap=Decimal("1000.00"), max_payout=Decimal("250.00")),
        volatility=VolatilityConfig(version="volatility-1.0.0", target="medium-high", index_target=Decimal("0.75"), tail_risk_band="high"),
        rtp=RTPConfig(version="rtp-1.0.0", target=Decimal("0.96"), confidence_level=Decimal("0.95"), max_exposure_threshold=Decimal("500.00"), max_payout_cap=Decimal("500.00")),
        features=FeatureConfig(version="features-1.0.0", multiplayer_enabled=True, tournament_enabled=True, jackpot_enabled=True, autospin_enabled=False),
        bonus=BonusConfig(version="bonus-1.0.0", enabled=True, frequency_band="moderate", max_bonus_payout=Decimal("25.00")),
    )


def build_runtime_manifest(
    reel_set: ReelSet = DEFAULT_REEL_SET,
    paylines: tuple[Payline, ...] = DEFAULT_PAYLINES,
    paytable: PaytableConfig = DEFAULT_PAYTABLE,
    *,
    jackpot: JackpotConfig | None = None,
    volatility: VolatilityConfig | None = None,
    rtp: RTPConfig | None = None,
    features: FeatureConfig | None = None,
    bonus: BonusConfig | None = None,
) -> MathManifest:
    base = default_math_manifest()
    reel_config = ReelConfig(
        version="reels-runtime-1.0.0",
        reel_count=reel_set.reel_count,
        visible_rows=paytable.rows,
        strips=tuple(
            ReelStripConfig(reel_id=reel.reel_id, stops=tuple(reel.stops))
            for reel in reel_set.reels
        ),
    )
    payline_config = PaylineConfig(version="paylines-runtime-1.0.0", lines=paylines)
    manifest = MathManifest(
        version="math-manifest-runtime-1.0.0",
        reel_config=reel_config,
        payline_config=payline_config,
        paytable=paytable,
        jackpot=jackpot or base.jackpot,
        volatility=volatility or base.volatility,
        rtp=rtp or base.rtp,
        features=features or base.features,
        bonus=bonus or base.bonus,
    )
    return manifest


def validate_math_manifest(manifest: MathManifest) -> None:
    validate_math_config(
        MathConfig(
            reel_config=manifest.reel_config,
            payline_config=manifest.payline_config,
            paytable=manifest.paytable,
            jackpot=manifest.jackpot,
            volatility=manifest.volatility,
            rtp=manifest.rtp,
            features=manifest.features,
            bonus=manifest.bonus,
        )
    )
    validate_exposure_threshold(manifest)
    if manifest.math_hash != deterministic_hash(math_manifest_payload(manifest)):
        raise ValueError("math hash mismatch")


def verify_math_hash(manifest: MathManifest, expected_hash: str) -> bool:
    return manifest.math_hash == expected_hash


def calculate_theoretical_max_payout(manifest: MathManifest, wager: Decimal) -> Decimal:
    max_line_multiplier = max((entry.multiplier for entry in manifest.paytable.entries), default=Decimal("0"))
    max_bonus = max(manifest.paytable.bonus_payouts.values(), default=Decimal("0"))
    max_jackpot = manifest.jackpot.max_payout
    max_line_total = wager * max_line_multiplier * Decimal(len(manifest.paylines))
    return (max_line_total + max_bonus + max_jackpot).quantize(Decimal("0.01"))


def calculate_theoretical_max_exposure(manifest: MathManifest, wager: Decimal) -> Decimal:
    return calculate_theoretical_max_payout(manifest, wager)


def validate_exposure_threshold(manifest: MathManifest, wager: Decimal | None = None) -> None:
    stake = wager or Decimal("1.00")
    max_exposure = calculate_theoretical_max_exposure(manifest, stake)
    if max_exposure > manifest.rtp.max_exposure_threshold:
        raise ValueError("configured exposure exceeds threshold")
    max_payout = calculate_theoretical_max_payout(manifest, stake)
    if max_payout > manifest.rtp.max_payout_cap:
        raise ValueError("configured payout exceeds cap")
