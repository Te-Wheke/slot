from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from functools import partial
from dataclasses import asdict
from decimal import Decimal
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import time
import sys

from slotgame.game.engine import SpinRequest, resolve_spin, verify_spin_replay
from slotgame.integration.operator import resolve_integration_round
from slotgame.math.manifest import (
    default_math_manifest,
    load_math_manifest,
)
from slotgame.math.simulation import (
    build_simulation_report,
    export_simulation_report,
    validate_simulation_report,
)
from slotgame.ui.components import PrototypeUIState
from slotgame.ui.bundle import write_demo_bundle
from slotgame.ui.render import render_prototype_page


DEFAULT_DEMO_OUTPUT_DIR = Path("demo-ui")
DEFAULT_DEMO_FILENAME = "demo.html"
DEFAULT_DEMO_HOST = "0.0.0.0"
DEFAULT_DEMO_PORT = 8080


def _decimal(value: str) -> Decimal:
    return Decimal(value)


def _browser_host(host: str) -> str:
    if host in {"0.0.0.0", "127.0.0.1", "::", "::1", "localhost"}:
        return "localhost"
    return host


def demo_browser_url(*, host: str, port: int, filename: str = DEFAULT_DEMO_FILENAME) -> str:
    return f"http://{_browser_host(host)}:{port}/{filename}"


def _open_browser_url(url: str) -> bool:
    commands: list[list[str]] = []
    if shutil.which("termux-open-url"):
        commands.append(["termux-open-url", url])
    if shutil.which("xdg-open"):
        commands.append(["xdg-open", url])
    if shutil.which("open"):
        commands.append(["open", url])
    commands.append([sys.executable, "-m", "webbrowser", url])
    for command in commands:
        try:
            completed = subprocess.run(command, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            continue
        if completed.returncode == 0:
            return True
    return False


def _demo_ui_request() -> SpinRequest:
    return SpinRequest(
        session_id="sess-demo",
        round_id="rnd-demo",
        operator_id="op-demo",
        jurisdiction="NZ",
        wager=Decimal("1.00"),
        client_seed="demo-seed",
        nonce=2,
        server_seed=b"a",
    )


def _demo_ui_requests() -> list[SpinRequest]:
    base = _demo_ui_request()
    requests = [base]
    for index, server_seed in enumerate((b"b", b"c", b"d"), start=1):
        requests.append(
            SpinRequest(
                session_id=base.session_id,
                round_id=f"{base.round_id}-{index}",
                operator_id=base.operator_id,
                jurisdiction=base.jurisdiction,
                wager=base.wager,
                client_seed=f"{base.client_seed}-{index}",
                nonce=base.nonce + index,
                server_seed=server_seed,
            )
        )
    return requests


def _build_demo_showcase_state(*, manifest) -> PrototypeUIState:
    requests = _demo_ui_requests()
    results = tuple(resolve_spin(request, math_manifest=manifest) for request in requests)
    return PrototypeUIState(
        round_result=results[0],
        showcase_rounds=results,
        math_manifest=manifest,
        bet_amount=requests[0].wager,
        muted=False,
        reduced_motion=False,
        demo_mode=True,
    )


def build_demo_ui_html(*, config: str | None = None) -> str:
    manifest = _load_manifest(config)
    state = _build_demo_showcase_state(manifest=manifest)
    return render_prototype_page(state)


def serve_ui_directory(
    *,
    output_dir: str | Path,
    host: str = DEFAULT_DEMO_HOST,
    port: int = DEFAULT_DEMO_PORT,
) -> ThreadingHTTPServer:
    directory = str(Path(output_dir).resolve())
    handler = partial(SimpleHTTPRequestHandler, directory=directory)
    httpd = ThreadingHTTPServer((host, port), handler)
    return httpd


def run_ui_server(
    *,
    output_dir: str | Path,
    host: str,
    port: int,
    config: str | None = None,
    open_browser: bool = True,
) -> None:
    manifest = _load_manifest(config)
    state = _build_demo_showcase_state(manifest=manifest)
    demo_path = write_demo_bundle(output_dir, state)
    httpd = serve_ui_directory(output_dir=output_dir, host=host, port=port)
    browser_url = demo_browser_url(host=host, port=httpd.server_address[1], filename=demo_path.name)
    print(browser_url, flush=True)
    print(f"Serving {demo_path.resolve()}", flush=True)
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    if open_browser:
        launched = _open_browser_url(browser_url)
        if not launched:
            print("Browser helper not available; open the URL above manually.", flush=True)
    try:
        while thread.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="slotgame")
    sub = parser.add_subparsers(dest="command", required=True)

    spin = sub.add_parser("spin", help="Resolve one deterministic spin")
    spin.add_argument("--session-id", required=True)
    spin.add_argument("--round-id", required=True)
    spin.add_argument("--operator-id", required=True)
    spin.add_argument("--jurisdiction", required=True)
    spin.add_argument("--wager", required=True, type=_decimal)
    spin.add_argument("--client-seed", required=True)
    spin.add_argument("--nonce", required=True, type=int)
    spin.add_argument("--server-seed-hex", required=True)

    sim = sub.add_parser("simulate-rtp", help="Run a local RTP simulation summary")
    sim.add_argument("--sample-count", required=True, type=int)
    sim.add_argument("--rtp-target", required=True, type=_decimal)
    sim.add_argument("--config", required=False)
    sim.add_argument("--output", required=False)

    export_math = sub.add_parser("export-math", help="Export a canonical math manifest")
    export_math.add_argument("--config", required=False)
    export_math.add_argument("--output", required=False)

    verify = sub.add_parser("verify-replay", help="Verify deterministic replay for one spin")
    verify.add_argument("--session-id", required=True)
    verify.add_argument("--round-id", required=True)
    verify.add_argument("--operator-id", required=True)
    verify.add_argument("--jurisdiction", required=True)
    verify.add_argument("--wager", required=True, type=_decimal)
    verify.add_argument("--client-seed", required=True)
    verify.add_argument("--nonce", required=True, type=int)
    verify.add_argument("--server-seed-hex", required=True)
    verify.add_argument("--config", required=False)

    render = sub.add_parser("render-ui", help="Render the prototype UI to HTML")
    render.add_argument("--session-id", required=True)
    render.add_argument("--round-id", required=True)
    render.add_argument("--operator-id", required=True)
    render.add_argument("--jurisdiction", required=True)
    render.add_argument("--wager", required=True, type=_decimal)
    render.add_argument("--client-seed", required=True)
    render.add_argument("--nonce", required=True, type=int)
    render.add_argument("--server-seed-hex", required=True)
    render.add_argument("--config", required=False)
    render.add_argument("--output", required=False)

    serve_ui = sub.add_parser("serve-ui", help="Generate and serve the demo UI locally")
    serve_ui.add_argument("--host", default=DEFAULT_DEMO_HOST)
    serve_ui.add_argument("--port", default=DEFAULT_DEMO_PORT, type=int)
    serve_ui.add_argument("--output-dir", default=str(DEFAULT_DEMO_OUTPUT_DIR))
    serve_ui.add_argument("--config", required=False)
    serve_ui.add_argument("--open-browser", action=argparse.BooleanOptionalAction, default=True)

    bundle = sub.add_parser("export-audit-bundle", help="Export a deterministic operator audit bundle")
    bundle.add_argument("--session-id", required=True)
    bundle.add_argument("--round-id", required=True)
    bundle.add_argument("--operator-id", required=True)
    bundle.add_argument("--player-id", required=True)
    bundle.add_argument("--jurisdiction", required=True)
    bundle.add_argument("--wager", required=True, type=_decimal)
    bundle.add_argument("--client-seed", required=True)
    bundle.add_argument("--nonce", required=True, type=int)
    bundle.add_argument("--server-seed-hex", required=True)
    bundle.add_argument("--config", required=False)
    bundle.add_argument("--output", required=False)

    return parser


def _load_manifest(path: str | None):
    if path:
        return load_math_manifest(path)
    return default_math_manifest()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "spin":
        manifest = _load_manifest(getattr(args, "config", None))
        result = resolve_spin(
            SpinRequest(
                session_id=args.session_id,
                round_id=args.round_id,
                operator_id=args.operator_id,
                jurisdiction=args.jurisdiction,
                wager=args.wager,
                client_seed=args.client_seed,
                nonce=args.nonce,
                server_seed=bytes.fromhex(args.server_seed_hex),
            ),
            math_manifest=manifest,
        )
        print(json.dumps(asdict(result), default=str, indent=2))
        return 0

    if args.command == "simulate-rtp":
        manifest = _load_manifest(args.config)
        report = build_simulation_report(manifest, total_spins=args.sample_count, wager=_decimal("1.00"))
        validate_simulation_report(report)
        output = export_simulation_report(report, args.output)
        print(output)
        return 0

    if args.command == "export-math":
        manifest = _load_manifest(args.config)
        output = manifest.to_json()
        if args.output:
            Path(args.output).write_text(output + "\n", encoding="utf-8")
        print(output)
        return 0

    if args.command == "verify-replay":
        manifest = _load_manifest(args.config)
        request = SpinRequest(
            session_id=args.session_id,
            round_id=args.round_id,
            operator_id=args.operator_id,
            jurisdiction=args.jurisdiction,
            wager=args.wager,
            client_seed=args.client_seed,
            nonce=args.nonce,
            server_seed=bytes.fromhex(args.server_seed_hex),
        )
        result = resolve_spin(request, math_manifest=manifest)
        verified = verify_spin_replay(request, result, math_manifest=manifest)
        print(json.dumps({"verified": verified, "math_hash": manifest.math_hash, "replay": asdict(result)}, default=str, indent=2))
        return 0 if verified else 1

    if args.command == "render-ui":
        manifest = _load_manifest(args.config)
        request = SpinRequest(
            session_id=args.session_id,
            round_id=args.round_id,
            operator_id=args.operator_id,
            jurisdiction=args.jurisdiction,
            wager=args.wager,
            client_seed=args.client_seed,
            nonce=args.nonce,
            server_seed=bytes.fromhex(args.server_seed_hex),
        )
        result = resolve_spin(request, math_manifest=manifest)
        state = PrototypeUIState(round_result=result, math_manifest=manifest, bet_amount=args.wager)
        html = render_prototype_page(state)
        if args.output:
            write_demo_bundle(args.output, state)
        elif args.output is None:
            # keep stdout behavior for ad-hoc inspection
            pass
        print(html)
        return 0

    if args.command == "serve-ui":
        run_ui_server(
            output_dir=args.output_dir,
            host=args.host,
            port=args.port,
            config=args.config,
            open_browser=args.open_browser,
        )
        return 0

    if args.command == "export-audit-bundle":
        manifest = _load_manifest(args.config)
        bundle = resolve_integration_round(
            session_id=args.session_id,
            round_id=args.round_id,
            operator_id=args.operator_id,
            player_id=args.player_id,
            jurisdiction=args.jurisdiction,
            wager_amount=args.wager,
            client_seed=args.client_seed,
            nonce=args.nonce,
            server_seed_hex=args.server_seed_hex,
            manifest=manifest,
        )
        output = json.dumps(bundle, sort_keys=True, indent=2, default=str)
        if args.output:
            Path(args.output).write_text(output + "\n", encoding="utf-8")
        print(output)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
