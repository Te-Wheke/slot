from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReelStrip:
    reel_id: str
    stops: tuple[str, ...]

    def symbol_at(self, stop_index: int) -> str:
        if not self.stops:
            raise ValueError("reel strip has no stops")
        return self.stops[stop_index % len(self.stops)]


@dataclass(frozen=True, slots=True)
class ReelSet:
    reels: tuple[ReelStrip, ...]

    @property
    def reel_count(self) -> int:
        return len(self.reels)

    def symbol_grid_from_stops(self, stops: tuple[int, ...], rows: int = 3) -> list[list[str]]:
        if len(stops) != self.reel_count:
            raise ValueError("stop count must match reel count")
        if rows <= 0:
            raise ValueError("rows must be positive")
        grid: list[list[str]] = []
        for row_index in range(rows):
            row: list[str] = []
            for reel_index, reel in enumerate(self.reels):
                symbol_index = (stops[reel_index] + row_index) % len(reel.stops)
                row.append(reel.symbol_at(symbol_index))
            grid.append(row)
        return grid


DEFAULT_REEL_SET = ReelSet(
    reels=(
        ReelStrip(
            reel_id="reel_1",
            stops=("CHERRY", "LEMON", "PLUM", "CHERRY", "BELL", "SEVEN", "LEMON", "PLUM"),
        ),
        ReelStrip(
            reel_id="reel_2",
            stops=("LEMON", "CHERRY", "BELL", "PLUM", "SEVEN", "BELL", "LEMON", "CHERRY"),
        ),
        ReelStrip(
            reel_id="reel_3",
            stops=("PLUM", "BELL", "CHERRY", "SEVEN", "LEMON", "PLUM", "CHERRY", "BELL"),
        ),
    )
)

