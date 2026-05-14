from __future__ import annotations

from pathlib import Path

from slotgame.ui.components import PrototypeUIState
from slotgame.ui.render import render_prototype_page
from slotgame.ui.styles import BASE_CSS


ASSET_DIR_NAME = "assets"
CSS_FILENAME = "slotgame-ui.css"
JS_FILENAME = "slotgame-ui.js"
SOURCE_ASSET_DIR = Path(__file__).with_name("assets")


def _source_asset(path_name: str) -> Path:
    return SOURCE_ASSET_DIR / path_name


def write_demo_assets(output_dir: str | Path) -> tuple[Path, Path]:
    output_dir = Path(output_dir)
    asset_dir = output_dir / ASSET_DIR_NAME
    asset_dir.mkdir(parents=True, exist_ok=True)

    css_path = asset_dir / CSS_FILENAME
    js_path = asset_dir / JS_FILENAME
    css_path.write_text(BASE_CSS.rstrip() + "\n", encoding="utf-8")
    js_path.write_text(_source_asset(JS_FILENAME).read_text(encoding="utf-8").rstrip() + "\n", encoding="utf-8")
    return css_path, js_path


def write_demo_html(output_path: str | Path, state: PrototypeUIState) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    html = render_prototype_page(state)
    output_path.write_text(html + "\n", encoding="utf-8")
    return output_path


def write_demo_bundle(output_target: str | Path, state: PrototypeUIState, html_name: str = "demo.html") -> Path:
    target = Path(output_target)
    if target.suffix.lower() == ".html":
        html_path = target
        output_dir = target.parent
    else:
        output_dir = target
        html_path = output_dir / html_name

    write_demo_assets(output_dir)
    write_demo_html(html_path, state)
    return html_path
