from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal


Method = Literal["GET", "POST"]


@dataclass(frozen=True, slots=True)
class ApiRoute:
    method: Method
    path: str
    purpose: str
    request_schema: dict[str, Any]
    response_schema: dict[str, Any]
    auth: Literal["operator_signed", "internal_signed", "public_readonly"]


API_CONTRACTS: list[ApiRoute] = [
    ApiRoute(
        method="POST",
        path="/v1/session/open",
        purpose="Open an operator-authorized session.",
        request_schema={"session_id": "string", "player_id": "string", "jurisdiction": "string"},
        response_schema={"status": "open", "session_hash": "string"},
        auth="operator_signed",
    ),
    ApiRoute(
        method="POST",
        path="/v1/wager/authorize",
        purpose="Request operator balance reservation and wager authorization.",
        request_schema={"session_id": "string", "round_id": "string", "amount": "decimal", "currency": "string"},
        response_schema={"authorized": "boolean", "reservation_ref": "string"},
        auth="operator_signed",
    ),
    ApiRoute(
        method="POST",
        path="/v1/round/resolve",
        purpose="Resolve a round from certified math and RNG proof.",
        request_schema={"round_id": "string", "client_seed": "string", "nonce": "int"},
        response_schema={"payout": "decimal", "proof_ref": "string"},
        auth="internal_signed",
    ),
    ApiRoute(
        method="POST",
        path="/v1/audit/bundle",
        purpose="Create a signed evidence bundle for a session or batch.",
        request_schema={"session_id": "string"},
        response_schema={"bundle_id": "string", "hash_root": "string"},
        auth="internal_signed",
    ),
    ApiRoute(
        method="GET",
        path="/v1/public/rules",
        purpose="Expose public game and fairness disclosures.",
        request_schema={},
        response_schema={"rtp": "string", "jackpot_rules": "object", "verification": "object"},
        auth="public_readonly",
    ),
]

