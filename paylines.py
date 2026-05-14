from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Payline:
    line_id: str
    row_indexes: tuple[int, ...]
    direction: Literal["ltr", "rtl"] = "ltr"

    def __post_init__(self) -> None:
        if not self.row_indexes:
            raise ValueError("payline must have at least one row index")
        if self.direction not in ("ltr", "rtl"):
            raise ValueError("payline direction must be ltr or rtl")


DEFAULT_PAYLINES: tuple[Payline, ...] = (
    Payline(line_id="top", row_indexes=(0, 0, 0)),
    Payline(line_id="middle", row_indexes=(1, 1, 1)),
    Payline(line_id="bottom", row_indexes=(2, 2, 2)),
)
