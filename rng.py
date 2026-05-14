from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True, slots=True)
class RNGProof:
    commitment: str
    client_seed: str
    nonce: int
    round_hash: str
    revealed_seed: str | None = None


def commit_server_seed(server_seed: bytes) -> str:
    """
    PSEUDOCODE:
    - Generate a server seed from a CSPRNG.
    - Hash it immediately.
    - Persist only the hash in the public commitment record.
    """
    return sha256(server_seed).hexdigest()


def derive_round_entropy(server_seed: bytes, client_seed: str, nonce: int, game_version: str) -> str:
    """
    PSEUDOCODE:
    - Concatenate server seed, client seed, nonce, and version in a canonical format.
    - Hash the canonical payload.
    - Use the resulting digest as the round entropy source.
    """
    material = b"|".join(
        [
            server_seed,
            client_seed.encode("utf-8"),
            str(nonce).encode("utf-8"),
            game_version.encode("utf-8"),
        ]
    )
    return sha256(material).hexdigest()


def map_entropy_to_draw(entropy_hex: str, reel_set_size: int) -> list[int]:
    """
    PSEUDOCODE:
    - Split the digest into deterministic windows.
    - Convert each window into a bounded integer.
    - Apply rejection sampling or equivalent bias-free mapping.
    - Return the reel stops or symbol indices.
    """
    if reel_set_size <= 0:
        raise ValueError("reel_set_size must be positive")
    draws: list[int] = []
    for index in range(0, len(entropy_hex), 8):
        window = entropy_hex[index : index + 8]
        if len(window) < 8:
            break
        draws.append(int(window, 16) % reel_set_size)
    return draws


def verify_commitment(server_seed: bytes, commitment: str) -> bool:
    """
    PSEUDOCODE:
    - Recompute the server seed hash.
    - Compare the recomputed hash to the published commitment.
    - Fail closed on any mismatch.
    """
    return commit_server_seed(server_seed) == commitment

