# ServeScope

Benchmark OpenAI-compatible chat endpoints and gate performance regressions.

Use Python 3.12+ in a virtual environment from the [repository](https://github.com/prkhunti/ServeScope).

```bash
python -m pip install .
python examples/demo.py
```

The demo starts a temporary server on localhost and exercises both outcomes.
For your own workloads, use `servescope bench --help` and `servescope compare --help`.
The SDK requires HTTPX and Pydantic as direct runtime dependencies.

Streaming measures time to first nonempty text, not role or metadata chunks.
Non-streaming TTFT and missing token usage are reported as unavailable. Reports
include raw measurements and workload identity, without prompts or generated text.
Failed requests remain in the error-rate denominator. No automatic retries or warmup.

`compare` rejects mismatched workloads and gates p95 latency, streaming TTFT, and
error rate. Exit codes are 0 for success, 1 for request failures/blocked comparisons,
and 2 for invalid input. Reports are not proof of universal model performance.

Use only endpoints and workloads you are authorized to test; requests may be billable.
The optional dashboard/API platform has its own dependencies under the `api` extra.
