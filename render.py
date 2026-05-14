from __future__ import annotations

from slotgame.ui.components import (
    PrototypeUIState,
    render_page_body,
    render_showcase_state_script,
)


def render_prototype_page(state: PrototypeUIState, asset_prefix: str = "assets") -> str:
    body = render_page_body(state)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Slot Game Prototype</title>
  <link rel="stylesheet" href="{asset_prefix}/slotgame-ui.css" />
  <script src="{asset_prefix}/slotgame-ui.js" defer></script>
</head>
<body data-ui-mode="showcase" data-phase="idle" data-demo-mode="{str(state.demo_mode).lower()}" data-reduced-motion="{str(state.reduced_motion).lower()}" data-muted="{str(state.muted).lower()}">
{body}
{render_showcase_state_script(state)}
</body>
</html>
"""
