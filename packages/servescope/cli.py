"""Endpoint benchmarking and report comparison commands."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from .benchmark import bench
from .compare import Thresholds, compare, summarize
from .models import BenchConfig, BenchReport


def _number(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def _table(report: BenchReport) -> str:
    lines = ["concurrency  p50(ms)  p95(ms)  TTFT-p95(ms)  output tok/s  errors"]
    for level in report.levels:
        row = summarize(level)
        lines.append(
            f"{level.concurrency:11}  {_number(row['p50_latency_ms']):>7}  "
            f"{_number(row['p95_latency_ms']):>7}  "
            f"{_number(row['p95_ttft_ms']):>12}  "
            f"{_number(row['output_tokens_per_sec']):>12}  "
            f"{row['error_rate']:.1%}"
        )
    lines.append("TTFT: first nonempty text. Token rates use reported usage, never estimates.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Run CLI commands with machine-readable results and CI statuses.

    Parameters
    ----------
    argv : list[str] or None
        Arguments or the current process arguments.

    Returns
    -------
    int
        0 for success/approval, 1 for request errors/blocked gate, 2 for invalid input.
    """
    parser = argparse.ArgumentParser(description="Benchmark LLM endpoints before you ship")
    commands = parser.add_subparsers(dest="command", required=True)
    measure = commands.add_parser("bench", help="Measure an OpenAI-compatible chat endpoint")
    measure.add_argument("--base-url", required=True)
    measure.add_argument("--model", required=True)
    measure.add_argument("--concurrency", default="1,5,10")
    measure.add_argument("--requests", type=int, default=20)
    measure.add_argument("--max-tokens", type=int, default=128)
    measure.add_argument("--prompt", default="Say hello in one short sentence.")
    measure.add_argument("--timeout", type=float, default=60.0)
    measure.add_argument("--no-stream", action="store_true")
    measure.add_argument("--api-key-env", help="Environment variable containing a bearer key")
    measure.add_argument("--output", type=Path, help="Create a raw JSON report (never overwrite)")
    measure.add_argument("--format", choices=["text", "json"], default="text")
    gate = commands.add_parser("compare", help="Gate candidate against baseline JSON reports")
    gate.add_argument("baseline", type=Path)
    gate.add_argument("candidate", type=Path)
    gate.add_argument("--max-p95-regression", type=float, default=15.0)
    gate.add_argument("--max-ttft-regression", type=float, default=10.0)
    gate.add_argument("--max-error-rate", type=float, default=1.0, help="Percent, not fraction")
    gate.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)
    try:
        if args.command == "compare":
            result = compare(
                BenchReport.model_validate_json(args.baseline.read_text(encoding="utf-8")),
                BenchReport.model_validate_json(args.candidate.read_text(encoding="utf-8")),
                Thresholds(
                    p95_latency_percent=args.max_p95_regression,
                    ttft_percent=args.max_ttft_regression,
                    error_rate_percent=args.max_error_rate,
                ),
            )
            if args.format == "json":
                print(json.dumps(result.to_dict(), indent=2))
            else:
                print("PERFORMANCE: " + ("PASS" if result.approved else "BLOCKED"))
                for row in result.levels:
                    print(
                        f"c={row['concurrency']}: p95 "
                        f"{_number(row['baseline']['p95_latency_ms'])} -> "
                        f"{_number(row['candidate']['p95_latency_ms'])} ms"
                    )
                for reason in result.violations:
                    print("- " + reason)
            return 0 if result.approved else 1
        config = BenchConfig(
            base_url=args.base_url,
            model=args.model,
            prompt=args.prompt,
            concurrency=[int(c) for c in args.concurrency.split(",")],
            requests=args.requests,
            max_tokens=args.max_tokens,
            timeout=args.timeout,
            stream=not args.no_stream,
        )
        key = os.environ.get(args.api_key_env) if args.api_key_env else None
        if args.api_key_env and not key:
            raise ValueError("Missing configured API key")
        # Reserve output before sending potentially billable benchmark requests.
        output = args.output.open("x", encoding="utf-8") if args.output else None
        try:
            report = asyncio.run(bench(config, api_key=key))
            if output is not None:
                output.write(report.model_dump_json(indent=2) + "\n")
        finally:
            if output is not None:
                output.close()
        print(report.model_dump_json(indent=2) if args.format == "json" else _table(report))
        return 1 if any(not s.success for level in report.levels for s in level.samples) else 0
    except (OSError, ValueError, TypeError, RuntimeError):
        print(
            "servescope: invalid input, missing credential, or unreadable/unwritable report. "
            "Check arguments and paths; existing output files are never overwritten.",
            file=sys.stderr,
        )
        return 2
