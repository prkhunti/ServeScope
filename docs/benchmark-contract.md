# Standalone benchmark contract v1.0

The CLI posts to `<base-url>/chat/completions`, using a user prompt, `max_tokens`,
`temperature: 0` and `stream`. Streaming also requests `stream_options.include_usage`.
Endpoints that reject these options are reported as failures; compatibility is not
inferred from an endpoint's product name. This version supports text output only.

## Measurement semantics

Every concurrency level sends exactly `requests` calls with a fixed worker pool.
Levels run sequentially, without warmups or automatic retries. A single HTTP client
reuses connections across levels. Each call has a total deadline excluding local
queue wait; latency includes dispatch, network and completion. There is no separate
server-queue measurement. The maximum concurrency is 256 and cannot exceed requests.

TTFT means first nonempty text delta, excluding role and usage events. The stream
must contain text and a `[DONE]` terminator; truncated/empty streams fail. A provider
that streams only tool calls or uses a different completion protocol needs an adapter.
Sync responses cannot reveal TTFT. Missing values remain null, not estimated zeros.

Successful requests determine p50/p95 distributions using the same linearly
interpolated percentile helper as the application, rounded to 0.01 ms. Failed
requests remain in the error-rate denominator. Throughput is successful requests,
or reported output tokens, divided by the entire level's wall time. If any successful
request lacks completion usage, token throughput is unavailable. Failed-request
tokens are excluded. There is no cost estimate in the CLI.

## Comparable reports and gates

Reports retain raw sample timings, usage and error codes. Comparison recomputes
statistics rather than trusting supplied aggregates. Counts must match the workload;
NaN, infinity, missing samples and duplicate concurrency levels are invalid.

Prompt hash, request count, output limit, timeout, temperature, streaming mode and
concurrency set must match. Endpoint and model may differ intentionally. This checks
configuration equivalence, not equal hardware, cache state, output quality or actual
generated length. Those factors still require experiment design and interpretation.

Default gates allow at most a 15% relative p95-latency increase, 10% relative p95-TTFT
increase, and 1% absolute request error rate in each level of either run. Sync runs
skip the TTFT gate. Exactly equal thresholds pass. Zero/missing baseline latency
and all-failed levels cannot pass. The comparison does not currently gate throughput.
Small sample percentiles are descriptive, not statistically established regressions.

`bench` exits 1 on any request failure while still saving valid partial-success
measurements. `compare` may tolerate failures up to its configured error threshold,
but cannot approve all-failed runs. Invalid input/file errors exit 2.

## SDK

```python
import asyncio
from servescope import BenchConfig, bench, compare

config = BenchConfig(base_url="http://127.0.0.1:8765/v1", model="synthetic",
                     concurrency=[1, 2], requests=10)
report = asyncio.run(bench(config))
print(report.model_dump_json(indent=2))
assert compare(report, report).approved
```

Use `await bench(...)` within an async application. Credentials can be passed as
`api_key` or selected by the CLI with `--api-key-env NAME`; no default key is read.
Missing explicitly selected credentials fail before any requests. Redirects and
environment proxies are disabled; TLS verification stays enabled.

Reports omit prompt text, generated text, credentials and response bodies. They
include endpoint/model identifiers and a prompt hash; review these before sharing.
Do not embed secrets in URLs or model names. Reports do not authenticate measurements.
Only benchmark endpoints/workloads you are authorized to test; calls can be billable.
