from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from hashlib import sha256
from typing import Any, Literal

from slotgame.domain.events import EventEnvelope
from slotgame.game.engine import SpinRequest, SpinResult, resolve_spin
from slotgame.math.manifest import MathManifest, build_runtime_manifest
from slotgame.math.serialization import canonical_json, deterministic_hash
from slotgame.ledger.memory import InMemoryLedger


OperatorDecision = Literal["authorized", "declined"]
SettlementDecision = Literal["accepted", "rejected"]

OPERATOR_ERROR_CODES: dict[str, str] = {
    "OPERATOR_INVALID_SIGNATURE": "Signature verification failed.",
    "OPERATOR_IDEMPOTENCY_CONFLICT": "Idempotency key reused with different payload.",
    "OPERATOR_SESSION_NOT_FOUND": "Session is not known to the operator boundary.",
    "OPERATOR_ROUND_MISMATCH": "Round metadata does not match the signed request.",
    "OPERATOR_JURISDICTION_BLOCKED": "Jurisdiction is blocked by operator policy.",
    "OPERATOR_AMOUNT_MISMATCH": "Amount does not match the signed request or response.",
    "OPERATOR_DECLINED_BY_POLICY": "Operator declined the request by policy.",
    "OPERATOR_SETTLEMENT_REPLAY": "Settlement acknowledgement replay detected.",
    "OPERATOR_CONFIG_HASH_MISMATCH": "Math hash does not match the signed contract.",
}

DEFAULT_OPERATOR_SIGNATURE_KEY_ID = "fixture-operator-key"
DEFAULT_OPERATOR_SIGNATURE_SECRET = "fixture-operator-secret"
SIGNATURE_VERSION = "operator-signature-v1"


def _message_payload(fields: dict[str, Any]) -> dict[str, Any]:
    return {
        "signature_version": SIGNATURE_VERSION,
        **fields,
    }


def _signature(payload: dict[str, Any], key_id: str, secret: str) -> str:
    material = canonical_json(payload) + "|" + key_id + "|" + secret
    return sha256(material.encode("utf-8")).hexdigest()


def sign_payload(payload: dict[str, Any], key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID, secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET) -> str:
    return _signature(payload, key_id, secret)


def verify_payload(payload: dict[str, Any], signature: str, key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID, secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET) -> bool:
    return sign_payload(payload, key_id=key_id, secret=secret) == signature


def build_idempotency_key(namespace: str, session_id: str, round_id: str, phase: str, math_hash: str) -> str:
    payload = {
        "namespace": namespace,
        "session_id": session_id,
        "round_id": round_id,
        "phase": phase,
        "math_hash": math_hash,
    }
    return "idem_" + deterministic_hash(payload)[:32]


@dataclass(frozen=True, slots=True)
class WagerAuthorizationRequest:
    request_id: str
    idempotency_key: str
    operator_id: str
    session_id: str
    round_id: str
    player_id: str
    jurisdiction: str
    currency: str
    wager_amount: Decimal
    client_seed: str
    nonce: int
    math_hash: str
    game_version: str
    signature_key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID
    signature: str = ""
    signature_version: str = SIGNATURE_VERSION

    def payload(self) -> dict[str, Any]:
        return _message_payload(
            {
                "request_id": self.request_id,
                "idempotency_key": self.idempotency_key,
                "operator_id": self.operator_id,
                "session_id": self.session_id,
                "round_id": self.round_id,
                "player_id": self.player_id,
                "jurisdiction": self.jurisdiction,
                "currency": self.currency,
                "wager_amount": str(self.wager_amount),
                "client_seed": self.client_seed,
                "nonce": self.nonce,
                "math_hash": self.math_hash,
                "game_version": self.game_version,
            }
        )

    def with_signature(self, secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET, key_id: str | None = None) -> "WagerAuthorizationRequest":
        signer = key_id or self.signature_key_id
        return replace(self, signature_key_id=signer, signature=sign_payload(self.payload(), key_id=signer, secret=secret))


@dataclass(frozen=True, slots=True)
class WagerAuthorizationResponse:
    request_id: str
    idempotency_key: str
    operator_id: str
    session_id: str
    round_id: str
    decision: OperatorDecision
    authorization_ref: str
    error_code: str | None
    math_hash: str
    game_version: str
    signature_key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID
    signature: str = ""
    signature_version: str = SIGNATURE_VERSION

    def payload(self) -> dict[str, Any]:
        return _message_payload(
            {
                "request_id": self.request_id,
                "idempotency_key": self.idempotency_key,
                "operator_id": self.operator_id,
                "session_id": self.session_id,
                "round_id": self.round_id,
                "decision": self.decision,
                "authorization_ref": self.authorization_ref,
                "error_code": self.error_code,
                "math_hash": self.math_hash,
                "game_version": self.game_version,
            }
        )

    def with_signature(self, secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET, key_id: str | None = None) -> "WagerAuthorizationResponse":
        signer = key_id or self.signature_key_id
        return replace(self, signature_key_id=signer, signature=sign_payload(self.payload(), key_id=signer, secret=secret))


@dataclass(frozen=True, slots=True)
class SettlementAcknowledgementRequest:
    request_id: str
    idempotency_key: str
    operator_id: str
    session_id: str
    round_id: str
    player_id: str
    jurisdiction: str
    currency: str
    wager_amount: Decimal
    payout_amount: Decimal
    authorization_ref: str
    round_hash: str
    math_hash: str
    game_version: str
    signature_key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID
    signature: str = ""
    signature_version: str = SIGNATURE_VERSION

    def payload(self) -> dict[str, Any]:
        return _message_payload(
            {
                "request_id": self.request_id,
                "idempotency_key": self.idempotency_key,
                "operator_id": self.operator_id,
                "session_id": self.session_id,
                "round_id": self.round_id,
                "player_id": self.player_id,
                "jurisdiction": self.jurisdiction,
                "currency": self.currency,
                "wager_amount": str(self.wager_amount),
                "payout_amount": str(self.payout_amount),
                "authorization_ref": self.authorization_ref,
                "round_hash": self.round_hash,
                "math_hash": self.math_hash,
                "game_version": self.game_version,
            }
        )

    def with_signature(self, secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET, key_id: str | None = None) -> "SettlementAcknowledgementRequest":
        signer = key_id or self.signature_key_id
        return replace(self, signature_key_id=signer, signature=sign_payload(self.payload(), key_id=signer, secret=secret))


@dataclass(frozen=True, slots=True)
class SettlementAcknowledgementResponse:
    request_id: str
    idempotency_key: str
    operator_id: str
    session_id: str
    round_id: str
    decision: SettlementDecision
    acknowledgement_ref: str
    error_code: str | None
    round_hash: str
    math_hash: str
    game_version: str
    signature_key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID
    signature: str = ""
    signature_version: str = SIGNATURE_VERSION

    def payload(self) -> dict[str, Any]:
        return _message_payload(
            {
                "request_id": self.request_id,
                "idempotency_key": self.idempotency_key,
                "operator_id": self.operator_id,
                "session_id": self.session_id,
                "round_id": self.round_id,
                "decision": self.decision,
                "acknowledgement_ref": self.acknowledgement_ref,
                "error_code": self.error_code,
                "round_hash": self.round_hash,
                "math_hash": self.math_hash,
                "game_version": self.game_version,
            }
        )

    def with_signature(self, secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET, key_id: str | None = None) -> "SettlementAcknowledgementResponse":
        signer = key_id or self.signature_key_id
        return replace(self, signature_key_id=signer, signature=sign_payload(self.payload(), key_id=signer, secret=secret))


def build_wager_authorization_request(
    *,
    request_id: str,
    operator_id: str,
    session_id: str,
    round_id: str,
    player_id: str,
    jurisdiction: str,
    currency: str,
    wager_amount: Decimal,
    client_seed: str,
    nonce: int,
    math_hash: str,
    game_version: str,
    idempotency_namespace: str = "wager_authorization",
) -> WagerAuthorizationRequest:
    return WagerAuthorizationRequest(
        request_id=request_id,
        idempotency_key=build_idempotency_key(idempotency_namespace, session_id, round_id, "authorize", math_hash),
        operator_id=operator_id,
        session_id=session_id,
        round_id=round_id,
        player_id=player_id,
        jurisdiction=jurisdiction,
        currency=currency,
        wager_amount=wager_amount,
        client_seed=client_seed,
        nonce=nonce,
        math_hash=math_hash,
        game_version=game_version,
    )


def build_wager_authorization_response(
    request: WagerAuthorizationRequest,
    *,
    decision: OperatorDecision = "authorized",
    authorization_ref: str,
    error_code: str | None = None,
    secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET,
    key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID,
) -> WagerAuthorizationResponse:
    response = WagerAuthorizationResponse(
        request_id=request.request_id,
        idempotency_key=request.idempotency_key,
        operator_id=request.operator_id,
        session_id=request.session_id,
        round_id=request.round_id,
        decision=decision,
        authorization_ref=authorization_ref,
        error_code=error_code,
        math_hash=request.math_hash,
        game_version=request.game_version,
        signature_key_id=key_id,
    )
    return response.with_signature(secret=secret, key_id=key_id)


def build_settlement_ack_request(
    *,
    request_id: str,
    operator_id: str,
    session_id: str,
    round_id: str,
    player_id: str,
    jurisdiction: str,
    currency: str,
    wager_amount: Decimal,
    payout_amount: Decimal,
    authorization_ref: str,
    round_hash: str,
    math_hash: str,
    game_version: str,
    idempotency_namespace: str = "settlement_ack",
) -> SettlementAcknowledgementRequest:
    return SettlementAcknowledgementRequest(
        request_id=request_id,
        idempotency_key=build_idempotency_key(idempotency_namespace, session_id, round_id, "settle", math_hash),
        operator_id=operator_id,
        session_id=session_id,
        round_id=round_id,
        player_id=player_id,
        jurisdiction=jurisdiction,
        currency=currency,
        wager_amount=wager_amount,
        payout_amount=payout_amount,
        authorization_ref=authorization_ref,
        round_hash=round_hash,
        math_hash=math_hash,
        game_version=game_version,
    )


def build_settlement_ack_response(
    request: SettlementAcknowledgementRequest,
    *,
    decision: SettlementDecision = "accepted",
    acknowledgement_ref: str,
    error_code: str | None = None,
    secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET,
    key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID,
) -> SettlementAcknowledgementResponse:
    response = SettlementAcknowledgementResponse(
        request_id=request.request_id,
        idempotency_key=request.idempotency_key,
        operator_id=request.operator_id,
        session_id=request.session_id,
        round_id=request.round_id,
        decision=decision,
        acknowledgement_ref=acknowledgement_ref,
        error_code=error_code,
        round_hash=request.round_hash,
        math_hash=request.math_hash,
        game_version=request.game_version,
        signature_key_id=key_id,
    )
    return response.with_signature(secret=secret, key_id=key_id)


def replayable_operator_fixture(
    *,
    manifest: MathManifest,
    request: WagerAuthorizationRequest,
    response: WagerAuthorizationResponse,
    settlement_request: SettlementAcknowledgementRequest,
    settlement_response: SettlementAcknowledgementResponse,
    result: SpinResult,
    ledger: InMemoryLedger,
) -> dict[str, Any]:
    stable_ledger_events: list[dict[str, Any]] = []
    stable_hash_root = "GENESIS"
    for event in ledger.events:
        stable_event = {
            "event_id": event.event_id,
            "event_type": event.event_type,
            "session_id": event.session_id,
            "operator_id": event.operator_id,
            "jurisdiction": event.jurisdiction,
            "version": event.version,
            "payload": event.payload,
            "hash_prev": stable_hash_root,
        }
        stable_hash_root = deterministic_hash(stable_event)
        stable_ledger_events.append(
            {
                "event_id": event.event_id,
                "event_type": event.event_type,
                "hash_prev": stable_event["hash_prev"],
                "hash_self": stable_hash_root,
            }
        )

    stable_ledger_event = {
        "event_id": result.ledger_event.event_id,
        "event_type": result.ledger_event.event_type,
        "hash_prev": result.ledger_event.hash_prev,
        "hash_self": stable_hash_root if stable_ledger_events else result.ledger_event.hash_self,
    }

    return {
        "fixture_version": "operator-integration-fixture-1.0.0",
        "math_hash": manifest.math_hash,
        "operator_request": request.payload() | {"signature": request.signature, "signature_key_id": request.signature_key_id},
        "operator_response": response.payload() | {"signature": response.signature, "signature_key_id": response.signature_key_id},
        "settlement_request": settlement_request.payload() | {"signature": settlement_request.signature, "signature_key_id": settlement_request.signature_key_id},
        "settlement_response": settlement_response.payload() | {"signature": settlement_response.signature, "signature_key_id": settlement_response.signature_key_id},
        "spin_result": {
            "round_id": result.round_id,
            "grid": result.grid,
            "paylines": [
                {
                    "line_id": line.line_id,
                    "symbols": list(line.symbols),
                    "matched_symbol": line.matched_symbol,
                    "match_count": line.match_count,
                    "win_amount": str(line.win_amount),
                }
                for line in result.paylines
            ],
            "payout": str(result.payout),
            "jackpot_contribution": str(result.jackpot_contribution),
            "proof": result.proof,
            "ledger_event": stable_ledger_event,
        },
        "ledger": {
            "hash_root": stable_hash_root,
            "event_count": len(stable_ledger_events),
            "session_events": stable_ledger_events,
        },
        "replay_checks": {
            "request_signature_valid": verify_payload(request.payload(), request.signature, key_id=request.signature_key_id),
            "response_signature_valid": verify_payload(response.payload(), response.signature, key_id=response.signature_key_id),
            "settlement_request_signature_valid": verify_payload(settlement_request.payload(), settlement_request.signature, key_id=settlement_request.signature_key_id),
            "settlement_response_signature_valid": verify_payload(settlement_response.payload(), settlement_response.signature, key_id=settlement_response.signature_key_id),
            "idempotency_key": request.idempotency_key,
            "settlement_idempotency_key": settlement_request.idempotency_key,
        },
    }


def export_audit_bundle(
    *,
    manifest: MathManifest,
    request: WagerAuthorizationRequest,
    response: WagerAuthorizationResponse,
    settlement_request: SettlementAcknowledgementRequest,
    settlement_response: SettlementAcknowledgementResponse,
    result: SpinResult,
    ledger: InMemoryLedger,
) -> dict[str, Any]:
    bundle = replayable_operator_fixture(
        manifest=manifest,
        request=request,
        response=response,
        settlement_request=settlement_request,
        settlement_response=settlement_response,
        result=result,
        ledger=ledger,
    )
    bundle["bundle_hash"] = deterministic_hash(bundle)
    return bundle


def round_hash_for_result(result: SpinResult) -> str:
    payload = {
        "round_id": result.round_id,
        "grid": result.grid,
        "paylines": [
            {
                "line_id": line.line_id,
                "symbols": list(line.symbols),
                "matched_symbol": line.matched_symbol,
                "match_count": line.match_count,
                "win_amount": str(line.win_amount),
            }
            for line in result.paylines
        ],
        "payout": str(result.payout),
        "jackpot_contribution": str(result.jackpot_contribution),
        "math_hash": result.proof.get("math_hash"),
    }
    return deterministic_hash(payload)


def resolve_integration_round(
    *,
    session_id: str,
    round_id: str,
    operator_id: str,
    player_id: str,
    jurisdiction: str,
    wager_amount: Decimal,
    client_seed: str,
    nonce: int,
    server_seed_hex: str,
    currency: str = "NZD",
    manifest: MathManifest | None = None,
    signing_key_id: str = DEFAULT_OPERATOR_SIGNATURE_KEY_ID,
    signing_secret: str = DEFAULT_OPERATOR_SIGNATURE_SECRET,
) -> dict[str, Any]:
    runtime_manifest = manifest or build_runtime_manifest()
    ledger = InMemoryLedger()
    request = build_wager_authorization_request(
        request_id=f"req_{round_id}",
        operator_id=operator_id,
        session_id=session_id,
        round_id=round_id,
        player_id=player_id,
        jurisdiction=jurisdiction,
        currency=currency,
        wager_amount=wager_amount,
        client_seed=client_seed,
        nonce=nonce,
        math_hash=runtime_manifest.math_hash,
        game_version="slot-core-1.0.0",
    ).with_signature(secret=signing_secret, key_id=signing_key_id)
    response = build_wager_authorization_response(
        request,
        decision="authorized",
        authorization_ref=f"auth_{round_id}",
        secret=signing_secret,
        key_id=signing_key_id,
    )
    result = resolve_spin(
        SpinRequest(
            session_id=session_id,
            round_id=round_id,
            operator_id=operator_id,
            jurisdiction=jurisdiction,
            wager=wager_amount,
            client_seed=client_seed,
            nonce=nonce,
            server_seed=bytes.fromhex(server_seed_hex),
        ),
        math_manifest=runtime_manifest,
        ledger=ledger,
    )
    settlement_request = build_settlement_ack_request(
        request_id=f"settle_{round_id}",
        operator_id=operator_id,
        session_id=session_id,
        round_id=round_id,
        player_id=player_id,
        jurisdiction=jurisdiction,
        currency=currency,
        wager_amount=wager_amount,
        payout_amount=result.payout,
        authorization_ref=response.authorization_ref,
        round_hash=round_hash_for_result(result),
        math_hash=runtime_manifest.math_hash,
        game_version="slot-core-1.0.0",
    ).with_signature(secret=signing_secret, key_id=signing_key_id)
    settlement_response = build_settlement_ack_response(
        settlement_request,
        decision="accepted",
        acknowledgement_ref=f"ack_{round_id}",
        secret=signing_secret,
        key_id=signing_key_id,
    )
    return export_audit_bundle(
        manifest=runtime_manifest,
        request=request,
        response=response,
        settlement_request=settlement_request,
        settlement_response=settlement_response,
        result=result,
        ledger=ledger,
    )
