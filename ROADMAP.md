# ServeScope roadmap

A narrow tool for reproducible endpoint measurements and explicit regression gates.
This is a prioritized backlog, not a release schedule.

## Working foundation

- `servescope bench`: OpenAI-compatible text chat, sync/stream modes, bounded concurrency.
- Raw JSON reports, workload identity, latency distributions and honest missing-data handling.
- `servescope compare`: matched-workload gates for p95 latency, TTFT and error rate.
- Python SDK, synthetic endpoint, local CI action and contribution entry points.
- Existing Docker API/dashboard with providers, persisted benchmarks and metrics.

## Next integrations

- Native Ollama and Anthropic CLI adapters with explicit stream/usage contracts.
- Tested vLLM/TGI/Ollama compatibility recipes, including unsupported options.
- Endpoint configuration files for multi-endpoint runs with environment-only secrets.
- Dashboard import of CLI reports without changing their measurement semantics.

## Improve experiment quality

- Warmups, repeated trials, recorded runtime/hardware context and confidence intervals.
- Realistic prompt datasets and seeded request ordering; compare generated lengths.
- Throughput regression gates with explicit missing-usage handling.
- Separate connection setup, queueing and token-generation timings where observable.
- Versioned schemas and richer comparison artifacts.

## Public release

- Validate wheel/source archives, supported Python versions and application checks.
- Verify registry name availability before publishing a package and versioned release.
- Confirm GitHub issues/labels and seed reviewed contributor tasks.
- Publish a standalone Action only once a corresponding release exists.

Package publication, hosted issue creation and a GitHub release remain pending.
