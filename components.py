from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from html import escape
import json

from slotgame.game.engine import SpinResult
from slotgame.math.manifest import MathManifest, calculate_theoretical_max_exposure


@dataclass(frozen=True, slots=True)
class PrototypeUIState:
    round_result: SpinResult
    math_manifest: MathManifest
    showcase_rounds: tuple[SpinResult, ...] = ()
    bet_amount: Decimal = Decimal("1.00")
    balance_display: Decimal = Decimal("100.00")
    jackpot_value: Decimal = Decimal("0.00")
    tournament_name: str = "Leaderboard Sprint"
    leaderboard_rank: str = "--"
    muted: bool = True
    reduced_motion: bool = False
    demo_mode: bool = True
    debug_mode: bool = False
    spin_in_progress: bool = False
    session_reminder: str = "Take breaks and play within limits."
    operator_rg_message: str = "Operator-controlled RG hooks are available at the integration boundary."
    countdown_placeholder: str = "--:--"


def _currency(value: Decimal) -> str:
    return f"NZ${value:.2f}"


def _celebration_class(payout: Decimal) -> str:
    if payout <= 0:
        return "hidden"
    if payout < Decimal("5.00"):
        return "celebration--small"
    if payout < Decimal("25.00"):
        return "celebration--medium"
    if payout < Decimal("100.00"):
        return "celebration--large"
    return "celebration--jackpot"


def _jackpot_percent(state: PrototypeUIState) -> int:
    if state.jackpot_value:
        return min(100, max(0, int((state.jackpot_value / Decimal("250.00")) * 100)))
    return 18


def _winning_lines(result: SpinResult) -> list[str]:
    return [line.line_id for line in result.paylines if line.win_amount > 0]


def _render_line_summary(result: SpinResult) -> list[str]:
    summaries: list[str] = []
    for line in result.paylines:
        if line.win_amount > 0:
            summaries.append(f"{line.line_id}: {', '.join(line.symbols)} -> {_currency(line.win_amount)}")
    return summaries


def _symbol_icon_markup(symbol: str) -> str:
    if symbol == "CHERRY":
        return """
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="cherry-g" cx="35%" cy="30%" r="70%">
              <stop offset="0%" stop-color="#ffd6dc"/>
              <stop offset="35%" stop-color="#ff5f87"/>
              <stop offset="100%" stop-color="#9e123d"/>
            </radialGradient>
            <linearGradient id="cherry-stem" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stop-color="#c6ff7a"/>
              <stop offset="100%" stop-color="#2d8f3a"/>
            </linearGradient>
          </defs>
          <path d="M60 20c-5 10-13 17-26 18" fill="none" stroke="url(#cherry-stem)" stroke-width="6" stroke-linecap="round"/>
          <path d="M60 20c8 11 15 16 28 18" fill="none" stroke="url(#cherry-stem)" stroke-width="6" stroke-linecap="round"/>
          <circle cx="44" cy="78" r="23" fill="url(#cherry-g)" />
          <circle cx="75" cy="80" r="25" fill="url(#cherry-g)" />
          <path d="M69 38c10-10 20-13 33-8-8 13-18 18-31 18z" fill="#3aa34b"/>
          <circle cx="38" cy="70" r="6" fill="rgba(255,255,255,0.55)"/>
          <circle cx="69" cy="73" r="7" fill="rgba(255,255,255,0.5)"/>
        </svg>
        """
    if symbol == "LEMON":
        return """
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="lemon-g" cx="34%" cy="28%" r="70%">
              <stop offset="0%" stop-color="#fff7c7"/>
              <stop offset="48%" stop-color="#ffe459"/>
              <stop offset="100%" stop-color="#d7a900"/>
            </radialGradient>
          </defs>
          <path d="M27 70c10-27 33-41 57-30 19 9 22 33 13 51-10 18-31 28-53 21-16-5-25-24-17-42z" fill="url(#lemon-g)" stroke="#fff4a3" stroke-width="4"/>
          <path d="M62 31c7-9 15-14 27-15-4 11-9 18-20 23" fill="#5fc95b"/>
          <path d="M43 50c14-12 31-13 49-5" fill="none" stroke="rgba(255,255,255,0.42)" stroke-width="7" stroke-linecap="round"/>
        </svg>
        """
    if symbol == "PLUM":
        return """
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="plum-g" cx="35%" cy="25%" r="72%">
              <stop offset="0%" stop-color="#f0dbff"/>
              <stop offset="40%" stop-color="#b861ff"/>
              <stop offset="100%" stop-color="#4b167b"/>
            </radialGradient>
          </defs>
          <path d="M62 18c6 7 14 11 24 12-5 10-10 15-18 19" fill="none" stroke="#6bdc77" stroke-width="6" stroke-linecap="round"/>
          <path d="M53 26c14 3 24 11 30 23 8 17 6 39-9 53-15 14-39 15-55 2-15-12-18-35-9-53 7-14 18-22 31-25 4 0 8 0 12 0z" fill="url(#plum-g)" stroke="#d8b2ff" stroke-width="4"/>
          <path d="M43 46c13-8 30-7 44 4" fill="none" stroke="rgba(255,255,255,0.4)" stroke-width="7" stroke-linecap="round"/>
        </svg>
        """
    if symbol == "BELL":
        return """
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <radialGradient id="bell-g" cx="35%" cy="30%" r="72%">
              <stop offset="0%" stop-color="#fff0bb"/>
              <stop offset="55%" stop-color="#f7c84b"/>
              <stop offset="100%" stop-color="#ac7a08"/>
            </radialGradient>
          </defs>
          <path d="M60 18c15 0 27 14 27 30 0 22 6 29 11 37H22c5-8 11-15 11-37 0-16 12-30 27-30z" fill="url(#bell-g)" stroke="#ffe49b" stroke-width="4"/>
          <path d="M43 85c5 10 9 15 17 15s12-5 17-15" fill="none" stroke="#8d5c06" stroke-width="6" stroke-linecap="round"/>
          <circle cx="60" cy="74" r="8" fill="#7d4d00"/>
          <path d="M46 43c8-8 18-11 29-10" fill="none" stroke="rgba(255,255,255,0.5)" stroke-width="7" stroke-linecap="round"/>
        </svg>
        """
    if symbol == "SEVEN":
        return """
        <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
          <defs>
            <linearGradient id="seven-g" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="#fff2b0"/>
              <stop offset="35%" stop-color="#ff8080"/>
              <stop offset="100%" stop-color="#9c0b22"/>
            </linearGradient>
          </defs>
          <path d="M28 28h68l-36 64h18l-6 18H34l35-64H28z" fill="url(#seven-g)" stroke="#ffe3b8" stroke-width="4" stroke-linejoin="round"/>
          <path d="M40 42c14-8 30-11 48-10" fill="none" stroke="rgba(255,255,255,0.55)" stroke-width="7" stroke-linecap="round"/>
        </svg>
        """
    return f"""
    <svg class="symbol__icon" viewBox="0 0 120 120" aria-hidden="true">
      <circle cx="60" cy="60" r="44" fill="#1b2140" stroke="#7dd3ff" stroke-width="4" />
      <text x="60" y="68" text-anchor="middle" font-size="42" font-family="Trebuchet MS, sans-serif" fill="#f5f7ff">{escape(symbol)}</text>
    </svg>
    """


def render_symbol_card(symbol: str, *, row_index: int, column_index: int, winning: bool = False, spinning: bool = False) -> str:
    classes = ["symbol-card", f"symbol-card--{symbol.lower()}"]
    if winning:
        classes.append("symbol-card--winning")
    if spinning:
        classes.append("symbol-card--spinning")
    return f"""
    <div class="symbol {' '.join(classes)}" data-row="{row_index}" data-column="{column_index}" data-symbol="{escape(symbol)}">
      <div class="symbol__frame">
        <div class="symbol__plate"></div>
        <div class="symbol__art">
          {_symbol_icon_markup(symbol)}
        </div>
        <div class="symbol__label">{escape(symbol)}</div>
      </div>
    </div>
    """


def _showcase_payload(state: PrototypeUIState) -> dict[str, object]:
    results = state.showcase_rounds or (state.round_result,)
    result = results[0]
    return {
        "current_result_index": 0,
        "result_sequence": [_serialize_round_result(round_result) for round_result in results],
        "math_hash": state.math_manifest.math_hash,
        "balance_display": _currency(state.balance_display),
        "bet_amount": _currency(state.bet_amount),
        "jackpot_percent": _jackpot_percent(state),
        "stop_schedule_ms": [720, 1020, 1320],
        "telemetry_timeline": [
            {"phase": "ui-ready", "at_ms": 0},
            {"phase": "spin-start", "at_ms": 0},
            {"phase": "audio-click", "at_ms": 0},
            {"phase": "audio-spin", "at_ms": 84},
            {"phase": "reel-1-stop", "at_ms": 720},
            {"phase": "reel-2-stop", "at_ms": 1020},
            {"phase": "reel-3-stop", "at_ms": 1320},
            {"phase": "settled", "at_ms": 1360},
            {"phase": "audio-win", "at_ms": 1400},
        ],
        "animation_profile": {
            "spin_duration_ms": 820,
            "stop_overshoot_ms": 180,
            "reel_bounce_ms": 560,
            "cabinet_flash_ms": 1200,
        },
        "reel_depth": 9,
        "muted": state.muted,
        "reduced_motion": state.reduced_motion,
        "demo_mode": state.demo_mode,
        "debug_mode": state.debug_mode,
    }


def _serialize_round_result(result: SpinResult) -> dict[str, object]:
    columns = [
        [result.grid[row_index][column_index] for row_index in range(len(result.grid))]
        for column_index in range(len(result.grid[0]))
    ]
    return {
        "round_id": result.round_id,
        "grid": result.grid,
        "columns": columns,
        "paylines": [
            {
                "line_id": line.line_id,
                "symbols": list(line.symbols),
                "matched_symbol": line.matched_symbol,
                "match_count": line.match_count,
                "win_amount": str(line.win_amount),
            }
            for line in result.paylines
        ],
        "winning_lines": _winning_lines(result),
        "payout": str(result.payout),
        "jackpot_contribution": str(result.jackpot_contribution),
        "proof": result.proof,
    }


def render_demo_banner(state: PrototypeUIState) -> str:
    return f"""
    <div class="banner" role="status" aria-live="polite">
      <strong>{'Premium mode' if state.demo_mode else 'Real-money mode'}</strong>
      <span>{'Browser presentation only. The page replays the already-resolved backend result with motion, sound, and proof.' if state.demo_mode else 'Settlement remains operator-controlled.'}</span>
    </div>
    """


def render_reels(state: PrototypeUIState) -> str:
    result = state.round_result
    winning_lines = set(_winning_lines(result))
    columns = []
    for column_index in range(len(result.grid[0])):
        column_symbols = [result.grid[row_index][column_index] for row_index in range(len(result.grid))]
        cells = []
        for row_index, symbol in enumerate(column_symbols):
            cells.append(
                render_symbol_card(
                    symbol,
                    row_index=row_index,
                    column_index=column_index,
                    winning=result.paylines[row_index].line_id in winning_lines,
                )
            )
        columns.append(
            f'<div class="reel-column reel-column--settled" data-column="{column_index}" data-column-symbols=\'{json.dumps(column_symbols)}\'><div class="reel-window"><div class="reel-track">{"".join(cells)}</div></div></div>'
        )
    win_lines = "".join(
        f'<div class="win-line{" is-active" if line_id in winning_lines else ""}" data-line-id="{line_id}"></div>'
        for line_id in ("top", "middle", "bottom")
    )
    return f"""
    <section class="panel cabinet-shell slot-stage" data-round-id="{escape(result.round_id)}" data-math-hash="{escape(state.math_manifest.math_hash)}">
      <header class="cabinet-shell__header">
        <div class="cabinet-heading">
          <h2 class="cabinet-heading__title">Casino showcase cabinet</h2>
          <div class="cabinet-heading__sub">Deterministic result rendering with replay-safe presentation only.</div>
        </div>
        <div class="cabinet-shell__badge"><strong>Math</strong> <span>{escape(state.math_manifest.math_hash[:12])}</span></div>
      </header>
      <div class="cabinet-marquee">
        <div class="cabinet-marquee__kicker">NZ-inspired premium slot showcase</div>
        <h3 class="cabinet-marquee__title">The Crown Signal</h3>
        <div class="cabinet-marquee__ribbon">Browser animation only. No fake outcomes, no hidden autoplay, no payout manipulation.</div>
      </div>
      <div class="cabinet-lamp-row" aria-hidden="true">{"".join('<span class="cabinet-lamp"></span>' for _ in range(7))}</div>
      <div class="cabinet-shell__screen">
        <div class="cabinet-flash" aria-hidden="true"></div>
        <div class="cabinet-screen-glare" aria-hidden="true"></div>
        <div class="reels-stage">
          <div class="reels" aria-label="Resolved slot grid">{"".join(columns)}</div>
          <div class="win-lines" aria-hidden="true">{win_lines}</div>
        </div>
      </div>
    </section>
    """


def render_controls(state: PrototypeUIState) -> str:
    disabled_attr = 'disabled="disabled"' if state.spin_in_progress else ""
    return f"""
    <section class="panel panel--tight panel--lifted" aria-label="spin controls">
      <header class="panel__header">
        <h3 class="panel__title">Spin controls</h3>
        <div class="panel__subtle">Presentation-only animation. The engine result is already fixed.</div>
      </header>
      <div class="control-row">
        <button class="button" data-action="demo-spin" {disabled_attr}>Spin</button>
        <button class="button button--secondary" disabled="disabled">Auto-spin placeholder</button>
        <button class="button button--secondary" data-action="toggle-mute" aria-pressed="{str(state.muted).lower()}">{'Muted' if state.muted else 'Sound on'}</button>
        <button class="button button--secondary" data-action="toggle-motion" aria-pressed="{str(state.reduced_motion).lower()}">{'Reduced motion on' if state.reduced_motion else 'Reduced motion off'}</button>
      </div>
    </section>
    """


def render_stats(state: PrototypeUIState) -> str:
    result = state.round_result
    max_exposure = calculate_theoretical_max_exposure(state.math_manifest, state.bet_amount)
    celebration = _celebration_class(result.payout)
    celebration_text = {
        "hidden": "No win",
        "celebration--small": "Small win",
        "celebration--medium": "Medium win",
        "celebration--large": "Large win",
        "celebration--jackpot": "Jackpot celebration",
    }[celebration]
    winning_lines = _render_line_summary(result)
    winning_lines_text = "; ".join(winning_lines) if winning_lines else "No winning paylines this round."
    return f"""
    <section class="panel panel--tight panel--lifted grid-2">
      <div class="stats-grid">
        <div class="stat-card"><span class="stat-card__label">Balance placeholder</span><div class="stat-card__value">{_currency(state.balance_display)}</div></div>
        <div class="stat-card"><span class="stat-card__label">Bet placeholder</span><div class="stat-card__value">{_currency(state.bet_amount)}</div></div>
        <div class="stat-card"><span class="stat-card__label">Win summary</span><div class="stat-card__value payout-figure" data-role="payout-figure">{_currency(result.payout)}</div></div>
        <div class="stat-card"><span class="stat-card__label">Round ID</span><div class="stat-card__value" data-role="round-id">{escape(result.round_id)}</div></div>
      </div>
      <div class="celebration {celebration}" data-role="celebration">
        <strong data-role="celebration-label">{celebration_text}</strong>
        <div class="panel__copy" data-role="celebration-lines">{escape(winning_lines_text)}</div>
        <div class="panel__copy" data-role="celebration-exposure">Max exposure check: {_currency(max_exposure)}</div>
      </div>
    </section>
    """


def render_jackpot_and_tournament(state: PrototypeUIState) -> str:
    jackpot_percent = _jackpot_percent(state)
    return f"""
    <section class="panel panel--tight panel--lifted grid-2">
      <div class="meter">
        <div class="panel__header">
          <h3 class="panel__title">Local jackpot</h3>
          <span class="panel__subtle">Placeholder progressive counter</span>
        </div>
        <div class="meter__meta">
          <span>Contribution animation</span>
          <span data-role="jackpot-value">{_currency(state.jackpot_value or Decimal('45.00'))}</span>
        </div>
        <div class="meter__bar">
          <div class="meter__fill is-animating" data-role="jackpot-fill" style="--meter-width: {jackpot_percent}%"></div>
        </div>
        <div class="panel__subtle">Truthful visual only. No predictive jackpot messaging.</div>
      </div>
      <div class="stat-card">
        <span class="stat-card__label">Tournament badge</span>
        <div class="stat-card__value">{escape(state.tournament_name)}</div>
        <div class="panel__subtle">Rank {escape(state.leaderboard_rank)} - Countdown {escape(state.countdown_placeholder)}</div>
      </div>
    </section>
    """


def render_telemetry_panel(state: PrototypeUIState) -> str:
    timeline = _showcase_payload(state)["telemetry_timeline"]
    timeline_text = ", ".join(f"{item['phase']}@{item['at_ms']}ms" for item in timeline)
    return f"""
    <section class="panel panel--tight panel--lifted telemetry-panel" aria-label="telemetry sync">
      <header class="panel__header">
        <h3 class="panel__title">Telemetry sync</h3>
        <div class="panel__subtle">Animation and audio share the same cue timeline.</div>
      </header>
      <div class="telemetry-grid">
        <div class="stat-card"><span class="stat-card__label">Phase</span><div class="stat-card__value" data-role="telemetry-phase">idle</div></div>
        <div class="stat-card"><span class="stat-card__label">Audio cue</span><div class="stat-card__value" data-role="telemetry-audio">waiting</div></div>
        <div class="stat-card"><span class="stat-card__label">Event count</span><div class="stat-card__value" data-role="telemetry-count">0</div></div>
        <div class="stat-card"><span class="stat-card__label">Last event</span><div class="stat-card__value" data-role="telemetry-last">ui-ready</div></div>
      </div>
      <div class="telemetry-strip" data-role="telemetry-log">{escape(timeline_text)}</div>
    </section>
    """


def render_proof_drawer(state: PrototypeUIState) -> str:
    proof_json = json.dumps(state.round_result.proof, sort_keys=True, indent=2)
    return f"""
    <section class="panel panel--tight drawer">
      <details>
        <summary>Provably fair proof</summary>
        <div class="proof-grid" style="margin-top: 12px;">
          <div class="stat-card"><span class="stat-card__label">Seed commitment</span><div class="stat-card__value" data-role="proof-commitment">{escape(str(state.round_result.proof.get('commitment', '')))}</div></div>
          <div class="stat-card"><span class="stat-card__label">Nonce</span><div class="stat-card__value" data-role="proof-nonce">{escape(str(state.round_result.proof.get('nonce', '')))}</div></div>
          <div class="stat-card"><span class="stat-card__label">Replay reference</span><div class="stat-card__value" data-role="proof-rng">{escape(str(state.round_result.proof.get('rng_hash', ''))[:24])}</div></div>
          <div class="stat-card"><span class="stat-card__label">Math hash</span><div class="stat-card__value" data-role="proof-math-hash">{escape(state.round_result.proof.get('math_hash', ''))}</div></div>
        </div>
        <pre class="proof-json" data-role="proof-json">{escape(proof_json)}</pre>
      </details>
    </section>
    """


def render_footer(state: PrototypeUIState) -> str:
    return f"""
    <footer class="panel panel--tight footer">
      <div>{escape(state.session_reminder)}</div>
      <div>{escape(state.operator_rg_message)}</div>
      <div>Debug math hash: <code>{escape(state.math_manifest.math_hash)}</code></div>
    </footer>
    """


def render_showcase_state_script(state: PrototypeUIState) -> str:
    payload = json.dumps(_showcase_payload(state), sort_keys=True, separators=(",", ":"), default=str).replace("</", "<\\/")
    return f'<script type="application/json" id="slotgame-showcase-data">{payload}</script>'


def render_showcase_client_script() -> str:
    return '<script src="assets/slotgame-ui.js" defer></script>'


def render_page_body(state: PrototypeUIState) -> str:
    left = "".join(
        [
            render_demo_banner(state),
            render_reels(state),
            render_controls(state),
            render_proof_drawer(state),
        ]
    )
    right = "".join(
        [
            render_stats(state),
            render_telemetry_panel(state),
            render_jackpot_and_tournament(state),
            render_footer(state),
        ]
    )
    return f"""
    <main class="app-shell showcase">
      <section class="hero-banner panel panel--tight panel--lifted">
        <div class="hero-banner__eyebrow">Premium NZ-inspired slot showcase</div>
        <h1 class="hero-banner__title">Trust-forward slot UI with deterministic replay</h1>
        <p class="hero-banner__copy">This surface renders a backend-resolved result and lets the browser replay the same outcome with polished motion, sound, and cabinet presentation. It does not generate new outcomes, alter RNG, or change settlement state.</p>
        <div class="hero-banner__meta">
          <span class="detail-chip">Playable showcase</span>
          <span class="detail-chip">Replay-safe presentation</span>
          <span class="detail-chip">No fake outcomes</span>
        </div>
      </section>
      <div class="layout">
        <div class="left-column">{left}</div>
        <div class="right-column">{right}</div>
      </div>
    </main>
    """
