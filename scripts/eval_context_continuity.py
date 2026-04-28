#!/usr/bin/env python3
"""Run the TutorClaw context continuity evaluation suite."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tutorclaw.evals import EvalMode, evaluate_suite_path, format_suite_report, get_builtin_suite_path


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Run TutorClaw context continuity evals.")
    parser.add_argument(
        "--suite",
        default=None,
        help="Path to a YAML or JSON continuity suite.",
    )
    parser.add_argument(
        "--builtin",
        choices=["demo", "interview", "professional"],
        default="demo",
        help="Built-in suite name to use when --suite is not provided.",
    )
    parser.add_argument(
        "--mode",
        choices=[mode.value for mode in EvalMode],
        default=EvalMode.FIXTURE.value,
        help="fixture uses deterministic stub outputs; live uses the configured LLM stack.",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format.",
    )
    args = parser.parse_args()

    suite_path = args.suite or str(get_builtin_suite_path(args.builtin))
    report = await evaluate_suite_path(suite_path, mode=EvalMode(args.mode))
    if args.format == "json":
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_suite_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
