"""HTTP, stream, measurement and gate failure contracts without services."""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
import pytest_asyncio
from pydantic import ValidationError
from servescope import BenchConfig, BenchReport, Thresholds, bench, compare, summarize
from servescope.benchmark import _request
from servescope.cli import main
from servescope.models import LevelResult, Sample


@pytest_asyncio.fixture(autouse=True)
async def _close_httpx_generators():
    # Match asyncio.run's generator shutdown in the CLI with pytest's loop lifecycle.
    yield
    await asyncio.get_running_loop().shutdown_asyncgens()


def _config(**changes):
    return BenchConfig(
        base_url="http://example.test/v1",
        model="synthetic",
        **{"concurrency": [1], "requests": 2, **changes},
    )


def _report(latency=100.0, ttft=20.0):
    config = _config()
    return BenchReport(
        model=config.model,
        base_url=config.base_url,
        workload=config.workload(),
        levels=[
            LevelResult(
                concurrency=1,
                wall_time_sec=1.0,
                samples=[
                    Sample(success=True, latency_ms=latency, ttft_ms=ttft, completion_tokens=10)
                    for _ in range(2)
                ],
            )
        ],
    )


@pytest.mark.asyncio
async def test_nonstream_missing_usage_is_unknown_and_ttft_unobservable():
    response = {"choices": [{"message": {"content": "hello"}}]}
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=response))
    report = await bench(_config(stream=False), transport=transport)
    stats = summarize(report.levels[0])
    assert stats["successful"] == 2
    assert stats["p95_ttft_ms"] is None
    assert stats["output_tokens_per_sec"] is None


@pytest.mark.asyncio
async def test_pool_bounds_concurrency_and_sends_exact_count():
    active = peak = calls = 0

    async def handle(request):
        nonlocal active, peak, calls
        active += 1
        peak = max(peak, active)
        calls += 1
        assert request.url.path == "/v1/chat/completions"
        assert json.loads(request.content)["max_tokens"] == 128
        await asyncio.sleep(0)
        active -= 1
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "ok"}}], "usage": {"completion_tokens": 2}},
        )

    report = await bench(
        _config(stream=False, concurrency=[2], requests=7), transport=httpx.MockTransport(handle)
    )
    assert calls == 7 and peak == 2
    assert summarize(report.levels[0])["output_tokens_per_sec"] > 0


@pytest.mark.asyncio
async def test_ttft_ignores_role_and_usage_events(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("servescope.benchmark.time.perf_counter", lambda: clock[0])

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            for second, body in [
                (1, {"choices": [{"delta": {"role": "assistant"}}]}),
                (2, {"choices": [{"delta": {"content": "hello"}}]}),
                (3, {"choices": [], "usage": {"completion_tokens": 5}}),
            ]:
                clock[0] = float(second)
                yield ("data: " + json.dumps(body) + "\n\n").encode()
            clock[0] = 4.0
            yield b"data: [DONE]\n\n"

    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, headers={"content-type": "text/event-stream"}, stream=Stream()
        )
    )
    async with httpx.AsyncClient(transport=transport) as client:
        sample = await _request(client, _config())
    assert sample.success and sample.ttft_ms == 2000.0
    assert sample.latency_ms == 4000.0 and sample.completion_tokens == 5


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "body",
    [
        'data: {"choices":[{"delta":{"content":"hi"}}]}\n\n',
        "data: [DONE]\n\n",
        "data: not-json\n\ndata: [DONE]\n\n",
        'data: {"error":{"message":"sensitive"}}\n\ndata: [DONE]\n\n',
    ],
)
async def test_truncated_empty_and_malformed_streams_fail(body):
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=body
        )
    )
    report = await bench(_config(), transport=transport)
    assert all(not sample.success for sample in report.levels[0].samples)
    assert "sensitive" not in report.model_dump_json()


@pytest.mark.asyncio
async def test_http_error_does_not_leak_key_or_response():
    transport = httpx.MockTransport(lambda request: httpx.Response(401, text="private body"))
    report = await bench(_config(), api_key="private key", transport=transport)
    assert report.levels[0].samples[0].error == "http_401"
    assert "private" not in report.model_dump_json()


@pytest.mark.asyncio
async def test_total_request_deadline():
    async def slow(request):
        await asyncio.sleep(1)
        return httpx.Response(200)

    report = await bench(_config(timeout=0.001), transport=httpx.MockTransport(slow))
    assert all(sample.error == "timeout" for sample in report.levels[0].samples)


@pytest.mark.parametrize(
    "changes",
    [
        {"requests": 0},
        {"concurrency": []},
        {"concurrency": [1, 1]},
        {"concurrency": [3]},
        {"concurrency": [True]},
        {"timeout": float("nan")},
        {"base_url": "https://key@example.test/v1"},
        {"base_url": "https://example.test/v1?token=secret"},
    ],
)
def test_invalid_workloads(changes):
    with pytest.raises((ValidationError, TypeError)):
        values = _config().model_dump()
        values.update(changes)
        BenchConfig.model_validate(values)


def test_same_report_passes_and_latency_regression_blocks():
    assert compare(_report(), _report()).approved
    assert not compare(_report(), _report(latency=116.0)).approved
    assert compare(_report(), _report(latency=115.0)).approved


def test_ttft_regression_blocks():
    assert not compare(_report(), _report(ttft=23.0)).approved


def test_model_or_endpoint_may_change_but_workload_must_match():
    candidate = _report()
    candidate.model = "other-model"
    candidate.base_url = "http://other.test/v1"
    assert compare(_report(), candidate).approved
    candidate.workload.max_tokens += 1
    assert not compare(_report(), candidate).approved


def test_missing_concurrency_refuses_comparison():
    candidate = _report()
    candidate.levels[0].concurrency = 2
    assert not compare(_report(), candidate).approved


def test_errors_block_and_all_failed_metrics_are_unknown():
    candidate = _report()
    candidate.levels[0].samples = [
        Sample(success=False, latency_ms=10.0, error="http_500") for _ in range(2)
    ]
    assert summarize(candidate.levels[0])["p95_latency_ms"] is None
    assert not compare(_report(), candidate, Thresholds(error_rate_percent=100.0)).approved


def test_zero_baseline_cannot_approve_relative_regression():
    assert not compare(_report(latency=0.0, ttft=0.0), _report()).approved


@pytest.mark.parametrize("mutation", ["empty", "duplicate", "missing", "nan"])
def test_invalid_reports_rejected(mutation):
    candidate = _report()
    if mutation == "empty":
        candidate.levels = []
    elif mutation == "duplicate":
        candidate.levels.append(candidate.levels[0])
    elif mutation == "missing":
        candidate.levels[0].samples.pop()
    else:
        candidate.levels[0].samples[0].latency_ms = float("nan")
    with pytest.raises(ValidationError):
        compare(_report(), candidate)


def test_compare_cli_exit_codes(tmp_path, capsys):
    baseline = tmp_path / "base.json"
    candidate = tmp_path / "candidate.json"
    baseline.write_text(_report().model_dump_json())
    candidate.write_text(_report(latency=200.0).model_dump_json())
    assert main(["compare", str(baseline), str(candidate), "--format", "json"]) == 1
    assert not json.loads(capsys.readouterr().out)["approved"]
    candidate.write_text("{}")
    assert main(["compare", str(baseline), str(candidate)]) == 2


def test_existing_output_is_not_overwritten(tmp_path):
    path = tmp_path / "report.json"
    path.write_text("keep")
    assert (
        main(
            ["bench", "--base-url", "http://example.test/v1", "--model", "x", "--output", str(path)]
        )
        == 2
    )
    assert path.read_text() == "keep"
