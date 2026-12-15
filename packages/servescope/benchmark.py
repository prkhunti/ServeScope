"""Bounded HTTP benchmark with strict streaming completion checks."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncGenerator
from contextlib import aclosing
from typing import Any, cast

import httpx

from .models import BenchConfig, BenchReport, LevelResult, Sample


def _usage(body: dict[str, Any]) -> int | None:
    usage = body.get("usage")
    if usage is None:
        return None
    value = usage.get("completion_tokens")
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise ValueError("Invalid usage")
    return value


async def _request(client: httpx.AsyncClient, config: BenchConfig) -> Sample:
    start = time.perf_counter()
    first = None
    tokens = None
    payload: dict[str, Any] = {
        "model": config.model,
        "messages": [{"role": "user", "content": config.prompt}],
        "max_tokens": config.max_tokens,
        "temperature": 0,
        "stream": config.stream,
    }
    if config.stream:
        payload["stream_options"] = {"include_usage": True}
    try:
        async with asyncio.timeout(config.timeout):
            async with client.stream(
                "POST", config.base_url + "/chat/completions", json=payload
            ) as response:
                response.raise_for_status()
                if config.stream:
                    if "text/event-stream" not in response.headers.get("content-type", ""):
                        raise ValueError("Expected event stream")
                    done = False
                    data: list[str] = []
                    stream_lines = cast(AsyncGenerator[str, None], response.aiter_lines())
                    async with aclosing(stream_lines) as lines:
                        async for line in lines:
                            if line.startswith("data:"):
                                data.append(line[5:].lstrip(" "))
                            elif line == "" and data:
                                event = "\n".join(data)
                                data = []
                                if event == "[DONE]":
                                    done = True
                                    break
                                body = json.loads(event)
                                if not isinstance(body, dict) or "error" in body:
                                    raise ValueError("Invalid stream event")
                                count = _usage(body)
                                if count is not None:
                                    tokens = count
                                choices = body.get("choices", [])
                                if choices:
                                    text = choices[0].get("delta", {}).get("content")
                                    if text is not None and not isinstance(text, str):
                                        raise ValueError("Invalid text delta")
                                    if text and first is None:
                                        first = time.perf_counter()
                    if not done or first is None:
                        raise ValueError("Truncated or empty text stream")
                else:
                    body = json.loads(await response.aread())
                    if "error" in body:
                        raise ValueError("Error response")
                    text = body["choices"][0]["message"]["content"]
                    if not isinstance(text, str) or not text:
                        raise ValueError("Expected nonempty text completion")
                    tokens = _usage(body)
        end = time.perf_counter()
        return Sample(
            success=True,
            latency_ms=(end - start) * 1000,
            ttft_ms=(first - start) * 1000 if first is not None else None,
            completion_tokens=tokens,
        )
    except Exception as exc:
        code = (
            f"http_{exc.response.status_code}"
            if isinstance(exc, httpx.HTTPStatusError)
            else "timeout"
            if isinstance(exc, TimeoutError | httpx.TimeoutException)
            else "request_or_protocol_error"
        )
        return Sample(success=False, latency_ms=(time.perf_counter() - start) * 1000, error=code)


async def bench(
    config: BenchConfig,
    *,
    api_key: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> BenchReport:
    """Benchmark an endpoint with fixed worker pools and no automatic retries.

    Parameters
    ----------
    config : BenchConfig
        Validated workload. Each level sends exactly requests calls.
    api_key : str or None
        Optional bearer credential; never saved in reports.
    transport : httpx.AsyncBaseTransport or None
        Optional transport for deterministic contract testing.

    Returns
    -------
    BenchReport
        Raw measurements. Failed requests remain in the error-rate denominator.
    """
    config = BenchConfig.model_validate(config.model_dump())
    headers = {"Accept-Encoding": "identity"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    levels = []
    async with httpx.AsyncClient(
        headers=headers,
        timeout=config.timeout,
        trust_env=False,
        follow_redirects=False,
        transport=transport,
        limits=httpx.Limits(
            max_connections=max(config.concurrency),
            max_keepalive_connections=max(config.concurrency),
        ),
    ) as client:
        for concurrency in config.concurrency:
            iterator = iter(range(config.requests))
            samples: list[Sample] = []

            async def worker() -> None:
                for _ in iterator:
                    samples.append(await _request(client, config))

            started = time.perf_counter()
            await asyncio.gather(*(worker() for _ in range(concurrency)))
            levels.append(
                LevelResult(
                    concurrency=concurrency,
                    wall_time_sec=time.perf_counter() - started,
                    samples=samples,
                )
            )
    return BenchReport(
        model=config.model, base_url=config.base_url, workload=config.workload(), levels=levels
    )
