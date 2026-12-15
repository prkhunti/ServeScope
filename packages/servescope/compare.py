"""Recompute statistics and compare equivalent workloads."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .models import BenchReport, LevelResult
from .stats import percentile


def summarize(level: LevelResult) -> dict[str, Any]:
    """Calculate successful-request distributions and wall-clock throughput.

    Parameters
    ----------
    level : LevelResult
        Raw results for one concurrency level.

    Returns
    -------
    dict[str, Any]
        Metrics with null for unobservable TTFT or unavailable token usage.
        Percentiles use linear interpolation; failed requests affect error rate.
    """
    successes = [sample for sample in level.samples if sample.success]
    latencies = [sample.latency_ms for sample in successes]
    ttfts = [sample.ttft_ms for sample in successes if sample.ttft_ms is not None]
    tokens = [sample.completion_tokens for sample in successes]
    return {
        "concurrency": level.concurrency,
        "requests": len(level.samples),
        "successful": len(successes),
        "error_rate": (len(level.samples) - len(successes)) / len(level.samples),
        "p50_latency_ms": percentile(latencies, 50) if latencies else None,
        "p95_latency_ms": percentile(latencies, 95) if latencies else None,
        "p95_ttft_ms": percentile(ttfts, 95) if ttfts else None,
        "requests_per_sec": len(successes) / level.wall_time_sec,
        "output_tokens_per_sec": sum(value for value in tokens if value is not None)
        / level.wall_time_sec
        if tokens and all(value is not None for value in tokens)
        else None,
    }


class Thresholds(BaseModel):
    """Maximum relative latency regressions and absolute error rate, in percent.

    Parameters
    ----------
    p95_latency_percent, ttft_percent : float
        Maximum relative increase from the baseline.
    error_rate_percent : float
        Maximum failed-request percentage in each compared level of either run.
    """

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    p95_latency_percent: float = Field(default=15.0, ge=0)
    ttft_percent: float = Field(default=10.0, ge=0)
    error_rate_percent: float = Field(default=1.0, ge=0, le=100)


@dataclass
class Comparison:
    """Performance gate result with recomputed side-by-side metrics.

    Attributes
    ----------
    approved : bool
        Both reports are comparable and every configured threshold passes.
    violations : list[str]
        Blocking reasons.
    levels : list[dict]
        Baseline/candidate metrics and relative changes by concurrency.
    """

    approved: bool
    violations: list[str]
    levels: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible comparison.

        Returns
        -------
        dict[str, Any]
            Versioned gate result.
        """
        return {"schema_version": "1.0", **asdict(self)}


def compare(
    baseline: BenchReport, candidate: BenchReport, thresholds: Thresholds | None = None
) -> Comparison:
    """Gate equivalent workloads, failing closed on missing or undefined metrics.

    Parameters
    ----------
    baseline, candidate : BenchReport
        Raw reports; endpoint and model may differ intentionally.
    thresholds : Thresholds or None
        Allowed regressions, defaulting to 15% latency, 10% TTFT and 1% errors.

    Returns
    -------
    Comparison
        Approval only when all matched levels satisfy the configured checks.
    """
    baseline = BenchReport.model_validate(baseline.model_dump())
    candidate = BenchReport.model_validate(candidate.model_dump())
    limits = Thresholds.model_validate((thresholds or Thresholds()).model_dump())
    if baseline.workload != candidate.workload:
        return Comparison(False, ["Workloads differ; comparison refused."], [])
    old = {level.concurrency: level for level in baseline.levels}
    new = {level.concurrency: level for level in candidate.levels}
    if old.keys() != new.keys():
        return Comparison(False, ["Concurrency levels differ; comparison refused."], [])
    violations = []
    rows = []
    for concurrency in sorted(old):
        left, right = summarize(old[concurrency]), summarize(new[concurrency])
        changes: dict[str, float | None] = {}
        for label, metrics in (("baseline", left), ("candidate", right)):
            if metrics["successful"] == 0:
                violations.append(f"c={concurrency}: {label} has no successful requests.")
            if metrics["error_rate"] * 100 > limits.error_rate_percent:
                violations.append(f"c={concurrency}: {label} error rate exceeds limit.")
        metrics_to_check = {"p95_latency_ms": limits.p95_latency_percent}
        if baseline.workload.stream:
            metrics_to_check["p95_ttft_ms"] = limits.ttft_percent
        for metric, limit in metrics_to_check.items():
            before, after = left[metric], right[metric]
            if before is None or after is None or before <= 0:
                changes[metric] = None
                violations.append(f"c={concurrency}: {metric} cannot be compared.")
                continue
            change = (after - before) / before * 100
            changes[metric] = change
            if change > limit and not math.isclose(change, limit, rel_tol=1e-12, abs_tol=1e-12):
                violations.append(f"c={concurrency}: {metric} regression exceeds {limit:g}%.")
        rows.append(
            {
                "concurrency": concurrency,
                "baseline": left,
                "candidate": right,
                "regression_percent": changes,
            }
        )
    return Comparison(not violations, violations, rows)
