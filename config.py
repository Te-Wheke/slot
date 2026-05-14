from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterable, Literal
import json

from slotgame.game.paylines import Payline
from slotgame.game.paytable import PaytableConfig, PaytableEntry
from slotgame.game.reels import ReelSet, ReelStrip


Direction = Literal["ltr", "rtl"]


@dataclass(frozen=True, slots=True)
class ReelStripConfig:
    reel_id: str
    stops: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReelConfig:
    version: str
    reel_count: int
    visible_rows: int
    strips: tuple[ReelStripConfig, ...]


@dataclass(frozen=True, slots=True)
class PaylineConfig:
    version: str
    lines: tuple[Payline, ...]


@dataclass(frozen=True, slots=True)
class JackpotConfig:
    version: str
    contribution_rate: Decimal
    local_pool_cap: Decimal
    max_payout: Decimal


@dataclass(frozen=True, slots=True)
class VolatilityConfig:
    version: str
    target: str
    index_target: Decimal
    tail_risk_band: str


@dataclass(frozen=True, slots=True)
class RTPConfig:
    version: str
    target: Decimal
    confidence_level: Decimal
    max_exposure_threshold: Decimal
    max_payout_cap: Decimal


@dataclass(frozen=True, slots=True)
class FeatureConfig:
    version: str
    multiplayer_enabled: bool
    tournament_enabled: bool
    jackpot_enabled: bool
    autospin_enabled: bool


@dataclass(frozen=True, slots=True)
class BonusConfig:
    version: str
    enabled: bool
    frequency_band: str
    max_bonus_payout: Decimal


@dataclass(frozen=True, slots=True)
class MathConfig:
    reel_config: ReelConfig
    payline_config: PaylineConfig
    paytable: PaytableConfig
    jackpot: JackpotConfig
    volatility: VolatilityConfig
    rtp: RTPConfig
    features: FeatureConfig
    bonus: BonusConfig


def _as_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _ensure_mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("expected object")
    return value


def validate_reel_config(config: ReelConfig) -> None:
    if config.reel_count <= 0:
        raise ValueError("reel_count must be positive")
    if config.visible_rows <= 0:
        raise ValueError("visible_rows must be positive")
    if len(config.strips) != config.reel_count:
        raise ValueError("reel strip count must match reel_count")
    for strip in config.strips:
        if not strip.reel_id:
            raise ValueError("reel_id must be present")
        if not strip.stops:
            raise ValueError("reel stops cannot be empty")
        if any(not symbol for symbol in strip.stops):
            raise ValueError("reel stops must be non-empty strings")


def validate_payline_config(config: PaylineConfig, visible_rows: int, reel_count: int) -> None:
    if not config.lines:
        raise ValueError("at least one payline is required")
    seen_ids: set[str] = set()
    for line in config.lines:
        if line.line_id in seen_ids:
            raise ValueError("duplicate payline id")
        seen_ids.add(line.line_id)
        if len(line.row_indexes) != reel_count:
            raise ValueError("each payline must span the configured reel count")
        for row_index in line.row_indexes:
            if row_index < 0 or row_index >= visible_rows:
                raise ValueError("payline row index out of range")
        if line.direction not in ("ltr", "rtl"):
            raise ValueError("invalid payline direction")


def validate_paytable_config(config: PaytableConfig) -> None:
    if not config.entries:
        raise ValueError("paytable requires at least one payout entry")
    for entry in config.entries:
        if not entry.symbol:
            raise ValueError("payout symbol must not be empty")
        if entry.count <= 0:
            raise ValueError("payout count must be positive")
        if entry.multiplier < 0:
            raise ValueError("payout multiplier must be non-negative")
    if config.jackpot_contribution_rate < 0:
        raise ValueError("jackpot contribution rate must be non-negative")
    if config.rows <= 0:
        raise ValueError("visible rows must be positive")


def validate_math_config(math_config: MathConfig) -> None:
    validate_reel_config(math_config.reel_config)
    validate_payline_config(math_config.payline_config, math_config.reel_config.visible_rows, math_config.reel_config.reel_count)
    validate_paytable_config(math_config.paytable)
    if math_config.paytable.jackpot_contribution_rate != math_config.jackpot.contribution_rate:
        raise ValueError("jackpot contribution rate mismatch")
    if math_config.rtp.target <= 0 or math_config.rtp.target > 1:
        raise ValueError("RTP target must be between 0 and 1")
    if math_config.rtp.confidence_level <= 0 or math_config.rtp.confidence_level >= 1:
        raise ValueError("confidence level must be between 0 and 1")
    if math_config.rtp.max_exposure_threshold <= 0:
        raise ValueError("max exposure threshold must be positive")
    if math_config.rtp.max_payout_cap <= 0:
        raise ValueError("max payout cap must be positive")
    if math_config.jackpot.max_payout < 0 or math_config.jackpot.local_pool_cap < 0:
        raise ValueError("jackpot limits must be non-negative")


def reel_set_from_config(config: ReelConfig) -> ReelSet:
    validate_reel_config(config)
    return ReelSet(
        reels=tuple(
            ReelStrip(reel_id=strip.reel_id, stops=strip.stops)
            for strip in config.strips
        )
    )


def paylines_from_config(config: PaylineConfig) -> tuple[Payline, ...]:
    return config.lines


def paytable_from_config(config: PaytableConfig) -> PaytableConfig:
    validate_paytable_config(config)
    return config


def _parse_reel_strip(strip: dict[str, Any]) -> ReelStripConfig:
    stops_raw = strip.get("stops", [])
    expanded: list[str] = []
    for stop in stops_raw:
        if isinstance(stop, str):
            expanded.append(stop)
        else:
            symbol = stop.get("symbol")
            weight = int(stop.get("weight", 1))
            if weight <= 0:
                raise ValueError("weighted reel stops must have positive weight")
            expanded.extend([symbol] * weight)
    return ReelStripConfig(reel_id=str(strip.get("reel_id", "")), stops=tuple(expanded))


def _parse_paylines(config: dict[str, Any]) -> tuple[Payline, ...]:
    lines = []
    for raw in config.get("lines", []):
        lines.append(
            Payline(
                line_id=str(raw.get("line_id", "")),
                row_indexes=tuple(int(idx) for idx in raw.get("row_indexes", [])),
                direction=str(raw.get("direction", "ltr")),
            )
        )
    return tuple(lines)


def _parse_paytable(config: dict[str, Any]) -> PaytableConfig:
    symbol_payouts = _ensure_mapping(config.get("symbol_payouts", {}))
    entries: list[PaytableEntry] = []
    for symbol, payout_map in symbol_payouts.items():
        payout_map = _ensure_mapping(payout_map)
        for count, multiplier in payout_map.items():
            entries.append(
                PaytableEntry(
                    symbol=str(symbol),
                    count=int(count),
                    multiplier=_as_decimal(multiplier),
                )
            )
    bonus_payouts = MappingProxyType({str(k): _as_decimal(v) for k, v in _ensure_mapping(config.get("bonus_payouts", {})).items()})
    multiplier_config = MappingProxyType({str(k): _as_decimal(v) for k, v in _ensure_mapping(config.get("multipliers", {})).items()})
    return PaytableConfig(
        version=str(config.get("version", "paytable-unknown")),
        entries=tuple(entries),
        jackpot_contribution_rate=_as_decimal(config.get("jackpot_contribution_rate", "0")),
        rows=int(config.get("rows", 3)),
        min_match_count=int(config.get("min_match_count", 3)),
        bonus_payouts=bonus_payouts,
        multiplier_config=multiplier_config,
    )


def _parse_jackpot(config: dict[str, Any]) -> JackpotConfig:
    return JackpotConfig(
        version=str(config.get("version", "jackpot-unknown")),
        contribution_rate=_as_decimal(config.get("contribution_rate", "0")),
        local_pool_cap=_as_decimal(config.get("local_pool_cap", "0")),
        max_payout=_as_decimal(config.get("max_payout", "0")),
    )


def _parse_volatility(config: dict[str, Any]) -> VolatilityConfig:
    return VolatilityConfig(
        version=str(config.get("version", "volatility-unknown")),
        target=str(config.get("target", "medium")),
        index_target=_as_decimal(config.get("index_target", "0")),
        tail_risk_band=str(config.get("tail_risk_band", "medium")),
    )


def _parse_rtp(config: dict[str, Any]) -> RTPConfig:
    return RTPConfig(
        version=str(config.get("version", "rtp-unknown")),
        target=_as_decimal(config.get("target", "0.96")),
        confidence_level=_as_decimal(config.get("confidence_level", "0.95")),
        max_exposure_threshold=_as_decimal(config.get("max_exposure_threshold", "0")),
        max_payout_cap=_as_decimal(config.get("max_payout_cap", "0")),
    )


def _parse_features(config: dict[str, Any]) -> FeatureConfig:
    return FeatureConfig(
        version=str(config.get("version", "features-unknown")),
        multiplayer_enabled=bool(config.get("multiplayer_enabled", True)),
        tournament_enabled=bool(config.get("tournament_enabled", True)),
        jackpot_enabled=bool(config.get("jackpot_enabled", True)),
        autospin_enabled=bool(config.get("autospin_enabled", False)),
    )


def _parse_bonus(config: dict[str, Any]) -> BonusConfig:
    return BonusConfig(
        version=str(config.get("version", "bonus-unknown")),
        enabled=bool(config.get("enabled", True)),
        frequency_band=str(config.get("frequency_band", "moderate")),
        max_bonus_payout=_as_decimal(config.get("max_bonus_payout", "0")),
    )


def load_math_config(path: str | Path) -> MathConfig:
    data = _load_json(path)
    reel_config_raw = _ensure_mapping(data.get("reels", {}))
    payline_config_raw = _ensure_mapping(data.get("paylines", {}))
    paytable_raw = _ensure_mapping(data.get("paytable", {}))
    jackpot_raw = _ensure_mapping(data.get("jackpot", {}))
    volatility_raw = _ensure_mapping(data.get("volatility", {}))
    rtp_raw = _ensure_mapping(data.get("rtp", {}))
    features_raw = _ensure_mapping(data.get("features", {}))
    bonus_raw = _ensure_mapping(data.get("bonus", {}))

    reel_config = ReelConfig(
        version=str(reel_config_raw.get("version", "reels-unknown")),
        reel_count=int(reel_config_raw.get("reel_count", len(reel_config_raw.get("strips", [])))),
        visible_rows=int(reel_config_raw.get("visible_rows", 3)),
        strips=tuple(_parse_reel_strip(strip) for strip in reel_config_raw.get("strips", [])),
    )
    payline_config = PaylineConfig(version=str(payline_config_raw.get("version", "paylines-unknown")), lines=_parse_paylines(payline_config_raw))
    paytable = _parse_paytable(paytable_raw)
    jackpot = _parse_jackpot(jackpot_raw)
    volatility = _parse_volatility(volatility_raw)
    rtp = _parse_rtp(rtp_raw)
    features = _parse_features(features_raw)
    bonus = _parse_bonus(bonus_raw)
    math_config = MathConfig(
        reel_config=reel_config,
        payline_config=payline_config,
        paytable=paytable,
        jackpot=jackpot,
        volatility=volatility,
        rtp=rtp,
        features=features,
        bonus=bonus,
    )
    validate_math_config(math_config)
    return math_config


def math_config_to_dict(math_config: MathConfig) -> dict[str, Any]:
    return {
        "reels": {
            "version": math_config.reel_config.version,
            "reel_count": math_config.reel_config.reel_count,
            "visible_rows": math_config.reel_config.visible_rows,
            "strips": [
                {"reel_id": strip.reel_id, "stops": list(strip.stops)}
                for strip in math_config.reel_config.strips
            ],
        },
        "paylines": {
            "version": math_config.payline_config.version,
            "lines": [
                {
                    "line_id": line.line_id,
                    "row_indexes": list(line.row_indexes),
                    "direction": line.direction,
                }
                for line in math_config.payline_config.lines
            ],
        },
        "paytable": {
            "version": math_config.paytable.version,
            "symbol_payouts": {
                symbol: {str(count): str(multiplier) for count, multiplier in mapping.items()}
                for symbol, mapping in math_config.paytable.payout_by_symbol_and_count.items()
            },
            "bonus_payouts": dict(math_config.paytable.bonus_payouts),
            "multipliers": dict(math_config.paytable.multiplier_config),
            "jackpot_contribution_rate": str(math_config.paytable.jackpot_contribution_rate),
            "rows": math_config.paytable.rows,
            "min_match_count": math_config.paytable.min_match_count,
        },
        "jackpot": {
            "version": math_config.jackpot.version,
            "contribution_rate": str(math_config.jackpot.contribution_rate),
            "local_pool_cap": str(math_config.jackpot.local_pool_cap),
            "max_payout": str(math_config.jackpot.max_payout),
        },
        "volatility": {
            "version": math_config.volatility.version,
            "target": math_config.volatility.target,
            "index_target": str(math_config.volatility.index_target),
            "tail_risk_band": math_config.volatility.tail_risk_band,
        },
        "rtp": {
            "version": math_config.rtp.version,
            "target": str(math_config.rtp.target),
            "confidence_level": str(math_config.rtp.confidence_level),
            "max_exposure_threshold": str(math_config.rtp.max_exposure_threshold),
            "max_payout_cap": str(math_config.rtp.max_payout_cap),
        },
        "features": {
            "version": math_config.features.version,
            "multiplayer_enabled": math_config.features.multiplayer_enabled,
            "tournament_enabled": math_config.features.tournament_enabled,
            "jackpot_enabled": math_config.features.jackpot_enabled,
            "autospin_enabled": math_config.features.autospin_enabled,
        },
        "bonus": {
            "version": math_config.bonus.version,
            "enabled": math_config.bonus.enabled,
            "frequency_band": math_config.bonus.frequency_band,
            "max_bonus_payout": str(math_config.bonus.max_bonus_payout),
        },
    }
