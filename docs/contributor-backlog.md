# Starter contribution tasks

These are scoped proposals, not published GitHub issues.

| Task | Suggested labels | Acceptance criteria |
| --- | --- | --- |
| Add non-streaming example | good first issue, documentation | Show TTFT as unavailable. |
| Add missing-usage example | good first issue, documentation | Explain why tokens/sec is unavailable. |
| Add concurrency interpretation guide | good first issue, documentation | Distinguish per-worker count from total requests. |
| Add Unicode SSE fixture | good first issue, testing | Test byte-boundary splits without losing text. |
| Add malformed usage fixture | good first issue, testing | Reject invalid counts without exposing raw bodies. |
| Add CLI report schema export | integration | Versioned schema plus validation example. |
| Add vLLM recipe | integration | Verified request options and usage behavior. |
| Add TGI recipe | integration | Tested stream completion and error handling. |
| Add Ollama native adapter | provider | Distinguish native NDJSON from OpenAI SSE. |
| Add Anthropic adapter | provider | Correct text delta/usage timing and normalized errors. |
| Add endpoint configuration files | integration | Environment-only keys and exact workload provenance. |
| Add dashboard report import | integration | Preserve CLI measurement definitions. |
| Design warmup mode | benchmark | Exclude warmups from all counters and document cache effects. |
| Add repeated trials | benchmark | Record trial boundaries; no invented confidence claims. |
| Design throughput gates | benchmark | Missing usage blocks requested throughput checks. |
| Add realistic workload fixtures | benchmark | Licensed data, stable ordering and output-quality caveats. |

Discuss measurement and adapter contracts before implementation.
