from __future__ import annotations

from pathlib import Path


ASSET_DIR = Path(__file__).with_name("assets")
BASE_CSS = (ASSET_DIR / "slotgame-ui.css").read_text(encoding="utf-8")
