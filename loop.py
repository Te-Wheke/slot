from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class SpinInput:
    session_id: str
    round_id: str
    wager: Decimal
    client_seed: str
    nonce: int
    operator_ack_ref: str


@dataclass(frozen=True, slots=True)
class SpinOutcome:
    round_id: str
    symbols: list[int]
    payout: Decimal
    jackpot_contribution: Decimal
    proof_ref: str


def resolve_spin(spin_input: SpinInput) -> SpinOutcome:
    """
    PSEUDOCODE:
    1. Confirm the operator has authorized the wager.
    2. Load the latest certified game config and committed server seed.
    3. Derive round entropy from server seed, client seed, nonce, and version.
    4. Map entropy to symbol indices without bias.
    5. Apply the certified paytable.
    6. Compute jackpot contribution and any shared-pool impact.
    7. Append immutable ledger events for wager, resolution, and settlement.
    8. Return an outcome plus a proof reference for replay verification.
    """
    return SpinOutcome(
        round_id=spin_input.round_id,
        symbols=[0, 3, 7],
        payout=Decimal("0.00"),
        jackpot_contribution=Decimal("0.00"),
        proof_ref=f"proof:{spin_input.round_id}",
    )

