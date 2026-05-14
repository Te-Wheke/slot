from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from typing import Iterable

from slotgame.domain.events import EventEnvelope, RoundResolved
from slotgame.game.paylines import DEFAULT_PAYLINES, Payline
from slotgame.game.paytable import DEFAULT_PAYTABLE, PaytableConfig
from slotgame.game.reels import DEFAULT_REEL_SET, ReelSet
from slotgame.math.manifest import MathManifest, build_runtime_manifest, validate_math_manifest
from slotgame.math.rng import derive_round_entropy, verify_commitment
from slotgame.math.rtp import evaluate_rtp
from slotgame.ledger.memory import InMemoryLedger


@dataclass(frozen=True, slots=True)
class SpinRequest:
    session_id: str
    round_id: str
    operator_id: str
    jurisdiction: str
    wager: Decimal
    client_seed: str
    nonce: int
    server_seed: bytes
    game_version: str = "slot-core-1.0.0"


@dataclass(frozen=True, slots=True)
class LineEvaluation:
    line_id: str
    symbols: tuple[str, ...]
    matched_symbol: str | None
    match_count: int
    win_amount: Decimal


@dataclass(frozen=True, slots=True)
class SpinResult:
    round_id: str
    grid: list[list[str]]
    paylines: list[LineEvaluation]
    payout: Decimal
    jackpot_contribution: Decimal
    rng_commitment: str
    rng_hash: str
    proof: dict[str, object]
    ledger_event: EventEnvelope


def _draw_stops(entropy_hex: str, reel_set: ReelSet) -> tuple[int, ...]:
    stops: list[int] = []
    cursor = 0
    for reel in reel_set.reels:
        if cursor + 8 > len(entropy_hex):
            cursor = 0
        chunk = entropy_hex[cursor : cursor + 8]
        raw_value = int(chunk, 16)
        stop = raw_value % len(reel.stops)
        stops.append(stop)
        cursor += 8
    return tuple(stops)


def evaluate_payline(grid: list[list[str]], payline: Payline, paytable: PaytableConfig, wager: Decimal) -> LineEvaluation:
    ordered_rows = payline.row_indexes if payline.direction == "ltr" else tuple(reversed(payline.row_indexes))
    symbols = tuple(grid[row_index][reel_index] for reel_index, row_index in enumerate(ordered_rows))
    first = symbols[0]
    if all(symbol == first for symbol in symbols):
        multiplier = paytable.payout_multiplier(first, len(symbols))
        return LineEvaluation(
            line_id=payline.line_id,
            symbols=symbols,
            matched_symbol=first,
            match_count=len(symbols),
            win_amount=(wager * multiplier).quantize(Decimal("0.01")),
        )
    return LineEvaluation(
        line_id=payline.line_id,
        symbols=symbols,
        matched_symbol=None,
        match_count=0,
        win_amount=Decimal("0.00"),
    )


def resolve_spin(
    request: SpinRequest,
    *,
    reel_set: ReelSet = DEFAULT_REEL_SET,
    paylines: Iterable[Payline] = DEFAULT_PAYLINES,
    paytable: PaytableConfig = DEFAULT_PAYTABLE,
    ledger: InMemoryLedger | None = None,
    math_manifest: MathManifest | None = None,
) -> SpinResult:
    if request.wager <= 0:
        raise ValueError("wager must be positive")
    if paytable.rows != 3:
        raise ValueError("this prototype expects 3-row reels")

    paylines_tuple = tuple(paylines)
    manifest = math_manifest or build_runtime_manifest(reel_set=reel_set, paylines=paylines_tuple, paytable=paytable)
    if math_manifest is not None and (
        manifest.reel_set != reel_set
        or manifest.paylines != paylines_tuple
        or manifest.paytable != paytable
    ):
        raise ValueError("math manifest does not match runtime configuration")
    validate_math_manifest(manifest)

    commitment = sha256(request.server_seed).hexdigest()
    if not verify_commitment(request.server_seed, commitment):
        raise ValueError("server seed commitment verification failed")

    rng_hash = derive_round_entropy(request.server_seed, request.client_seed, request.nonce, request.game_version)
    stops = _draw_stops(rng_hash, reel_set)
    grid = reel_set.symbol_grid_from_stops(stops, rows=paytable.rows)
    line_results = [evaluate_payline(grid, payline, paytable, request.wager) for payline in paylines_tuple]
    payout = sum((line.win_amount for line in line_results), Decimal("0.00")).quantize(Decimal("0.01"))
    jackpot_contribution = (request.wager * paytable.jackpot_contribution_rate).quantize(Decimal("0.01"))
    rtp_result = evaluate_rtp(request.wager, payout / request.wager if request.wager else Decimal("0"), paytable.jackpot_contribution_rate)

    proof = {
        "game_version": request.game_version,
        "commitment": commitment,
        "client_seed": request.client_seed,
        "nonce": request.nonce,
        "rng_hash": rng_hash,
        "stops": stops,
        "server_seed_reveal": request.server_seed.hex(),
        "paytable_version": paytable.version,
        "reel_count": reel_set.reel_count,
        "math_hash": manifest.math_hash,
        "math_version": manifest.version,
    }

    event = EventEnvelope(
        event_id=f"evt_{request.round_id}",
        event_type="round_resolved",
        occurred_at=datetime.now(tz=timezone.utc),
        session_id=request.session_id,
        operator_id=request.operator_id,
        jurisdiction=request.jurisdiction,
        version=request.game_version,
        payload={
            "round_id": request.round_id,
            "grid": grid,
            "paylines": [
                {
                    "line_id": result.line_id,
                    "symbols": list(result.symbols),
                    "matched_symbol": result.matched_symbol,
                    "match_count": result.match_count,
                    "direction": payline.direction,
                    "row_indexes": list(payline.row_indexes),
                    "win_amount": str(result.win_amount),
                }
                for result, payline in zip(line_results, paylines_tuple)
            ],
            "payout": str(payout),
            "jackpot_contribution": str(jackpot_contribution),
            "math_hash": manifest.math_hash,
            "rng_proof": proof,
            "rtp": {
                "gross_payout": str(rtp_result.gross_payout),
                "jackpot_contribution": str(rtp_result.jackpot_contribution),
                "net_payout": str(rtp_result.net_payout),
            },
        },
    )

    stored_event = ledger.append(event) if ledger is not None else event

    return SpinResult(
        round_id=request.round_id,
        grid=grid,
        paylines=line_results,
        payout=payout,
        jackpot_contribution=jackpot_contribution,
        rng_commitment=commitment,
        rng_hash=rng_hash,
        proof=proof,
        ledger_event=stored_event,
    )


def verify_spin_replay(
    request: SpinRequest,
    result: SpinResult,
    *,
    reel_set: ReelSet = DEFAULT_REEL_SET,
    paylines: Iterable[Payline] = DEFAULT_PAYLINES,
    paytable: PaytableConfig = DEFAULT_PAYTABLE,
    math_manifest: MathManifest | None = None,
) -> bool:
    paylines_tuple = tuple(paylines)
    manifest = math_manifest or build_runtime_manifest(reel_set=reel_set, paylines=paylines_tuple, paytable=paytable)
    if math_manifest is not None and (
        manifest.reel_set != reel_set
        or manifest.paylines != paylines_tuple
        or manifest.paytable != paytable
    ):
        return False
    replayed = resolve_spin(
        request,
        reel_set=reel_set,
        paylines=paylines_tuple,
        paytable=paytable,
        ledger=None,
        math_manifest=manifest,
    )
    return (
        result.proof.get("math_hash") == manifest.math_hash
        and result.ledger_event.payload.get("math_hash") == manifest.math_hash
        and replayed.grid == result.grid
        and replayed.payout == result.payout
        and replayed.jackpot_contribution == result.jackpot_contribution
        and replayed.rng_commitment == result.rng_commitment
        and replayed.rng_hash == result.rng_hash
        and replayed.proof == result.proof
    )
