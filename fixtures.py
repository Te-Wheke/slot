from __future__ import annotations

from pathlib import Path
import json
from typing import Any

from slotgame.integration.operator import replayable_operator_fixture
from slotgame.math.serialization import canonical_json


def write_fixture(path: str | Path, payload: dict[str, Any]) -> None:
    Path(path).write_text(canonical_json(payload) + "\n", encoding="utf-8")


def load_fixture(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))

