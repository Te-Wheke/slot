from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Symbol:
    code: str
    display_name: str
    pays: bool = True


SYMBOLS: dict[str, Symbol] = {
    "CHERRY": Symbol(code="CHERRY", display_name="Cherry"),
    "LEMON": Symbol(code="LEMON", display_name="Lemon"),
    "PLUM": Symbol(code="PLUM", display_name="Plum"),
    "BELL": Symbol(code="BELL", display_name="Bell"),
    "SEVEN": Symbol(code="SEVEN", display_name="Seven"),
}

