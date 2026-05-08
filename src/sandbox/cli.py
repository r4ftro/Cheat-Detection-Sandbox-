"""Command-line entry point: ``cds``.

Subcommands:

* ``cds list``                 List scenarios and detectors.
* ``cds run <scenario>``       Run a scenario, print the incident report.
* ``cds demo``                 Shortcut for ``cds run all_in_one``.
* ``cds serve``                Launch the FastAPI dashboard.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sandbox.reporting import format_report_text, report_to_dict
from sandbox.scenarios import (
    SCENARIOS,
    build_default_detection_engine,
    list_scenarios,
    load_scenario,
)


def _cmd_list(_args: argparse.Namespace) -> int:
    print("Scenarios:")
    for s in list_scenarios():
        print(f"  - {s.name:<18} {s.summary}")
    print()
    engine = build_default_detection_engine()
    print("Detectors:")
    for d in engine.detectors:
        print(f"  - {d.name:<18} {d.description}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    if args.scenario not in SCENARIOS:
        print(f"unknown scenario: {args.scenario}", file=sys.stderr)
        return 2
    sim = load_scenario(args.scenario, seed=args.seed)
    detection = build_default_detection_engine()
    report = detection.analyze(sim)

    if args.json:
        out = json.dumps(report_to_dict(report), indent=2, default=str)
        if args.output:
            Path(args.output).write_text(out, encoding="utf-8")
            print(f"wrote {args.output}")
        else:
            print(out)
    else:
        text = format_report_text(report, color=not args.no_color and sys.stdout.isatty())
        if args.output:
            Path(args.output).write_text(text, encoding="utf-8")
            print(f"wrote {args.output}")
        else:
            print(text)
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    args.scenario = "all_in_one"
    return _cmd_run(args)


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn
    except ImportError:  # pragma: no cover - exercised only when uvicorn missing
        print("uvicorn is not installed. `pip install -e .` to install dependencies.", file=sys.stderr)
        return 2
    from sandbox.server.api import app

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cds",
        description="Cheat Detection Sandbox — educational anti-cheat simulation.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub_list = sub.add_parser("list", help="List scenarios and detectors.")
    sub_list.set_defaults(func=_cmd_list)

    sub_run = sub.add_parser("run", help="Run a scenario and print the report.")
    sub_run.add_argument("scenario", help="Scenario name (see `cds list`).")
    sub_run.add_argument("--seed", type=int, default=1337)
    sub_run.add_argument("--json", action="store_true", help="Emit JSON instead of text.")
    sub_run.add_argument("--output", "-o", help="Write to a file instead of stdout.")
    sub_run.add_argument("--no-color", action="store_true")
    sub_run.set_defaults(func=_cmd_run)

    sub_demo = sub.add_parser("demo", help="Run the all-in-one scenario.")
    sub_demo.add_argument("--seed", type=int, default=1337)
    sub_demo.add_argument("--json", action="store_true")
    sub_demo.add_argument("--output", "-o")
    sub_demo.add_argument("--no-color", action="store_true")
    sub_demo.set_defaults(func=_cmd_demo)

    sub_serve = sub.add_parser("serve", help="Start the dashboard web server.")
    sub_serve.add_argument("--host", default="127.0.0.1")
    sub_serve.add_argument("--port", type=int, default=8000)
    sub_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
