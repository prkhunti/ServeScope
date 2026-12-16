# ServeScope

Benchmark an LLM endpoint and stop a release when latency or errors exceed your limits.

[![CI](https://github.com/prkhunti/ServeScope/actions/workflows/ci.yml/badge.svg)](https://github.com/prkhunti/ServeScope/actions/workflows/ci.yml)
[![Standalone SDK](https://github.com/prkhunti/ServeScope/actions/workflows/sdk.yaml/badge.svg)](https://github.com/prkhunti/ServeScope/actions/workflows/sdk.yaml)
[![Local Qwen benchmark](https://github.com/prkhunti/ServeScope/actions/workflows/qwen.yaml/badge.svg)](https://github.com/prkhunti/ServeScope/actions/workflows/qwen.yaml)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](infra/docker-compose.yaml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

ServeScope extends [inferX](https://github.com/prkhunti/inferX) with a standalone
Python SDK, a command-line benchmark and a comparison step for CI. Choose the
smallest setup that answers your question.

| Goal | Start here | Requirements |
| --- | --- | --- |
| See a regression pass and fail | [Run the CLI demo](#quick-start-cli-demo) | Python 3.12+ |
| Measure your own chat endpoint | [Benchmark an endpoint](#benchmark-an-endpoint) | Python and a compatible server |
| Explore the dashboard without a model | [Run echo](#fast-start-offline-echo) | Docker Compose and Make |
| Test a real local model | [Run Qwen](#quick-start-real-local-qwen) | Docker Compose, Make and space for the model |

![ServeScope dashboard with latency percentiles, throughput and the latency distribution for a synthetic run](docs/images/echo-benchmark.png)

*The dashboard shows the included echo suite. Its synthetic timings illustrate the charts and say nothing about a real model's speed.*

## Why ServeScope

A change can lower median latency while making the slowest requests worse.
ServeScope repeats the same workload at several concurrency levels so you can
see where the slowdown starts, inspect failed requests and decide whether to ship.

## Key Features

- Measure median and p95 latency, time to first text (TTFT), throughput and error rate.
- Compare raw JSON reports with explicit thresholds and machine-readable exit codes.
- Run synchronous and streaming workloads against OpenAI-compatible text chat APIs.
- Use the optional dashboard to explore provider choices, YAML suites and request traces.
- Reproduce the examples with synthetic data and no provider credentials.

## Quick Start: CLI Demo

Clone the repository or [download the ZIP](https://github.com/prkhunti/ServeScope/archive/refs/heads/main.zip)
and open the extracted folder. Run all examples from the repository root.

```bash
git clone https://github.com/prkhunti/ServeScope.git
cd ServeScope
```

On macOS or Linux, use a Python 3.12 or newer interpreter.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python examples/demo.py
```

On Windows, PowerShell can run the environment directly.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe examples/demo.py
```

The demo starts a temporary server on localhost, makes synthetic requests and
checks two decisions. The control should print **PERFORMANCE: PASS**. A second
run with added delay should print **PERFORMANCE: BLOCKED**. The demo exits zero
when both decisions are correct, stops the server and removes temporary reports.
These timings only test the tool. To keep the reports, follow the
[manual example](examples/README.md).

The standalone package needs HTTPX and Pydantic. Install from this checkout.
A registry release has not been published by this project.

## Benchmark an endpoint

With your Python environment active, replace the URL and model below with an
authorized OpenAI-compatible chat server. ServeScope appends `/chat/completions`
to the base URL. Its own dashboard API uses a different protocol.

```bash
servescope bench \
  --base-url http://127.0.0.1:8765/v1 \
  --model synthetic \
  --concurrency 1,2 \
  --requests 10 \
  --output baseline.json
```

For the exact command above, first run `python examples/mock_endpoint.py` in
another terminal. Ten requests at each of two concurrency levels means 20 calls.
Hosted calls may be billable. Pass `--api-key-env MY_PROVIDER_KEY` to read a
bearer token from that environment variable. Use `--no-stream` for synchronous
responses. Run `servescope bench --help` for prompt, timeout and output limits.

Output files are created once. Use fresh filenames for subsequent runs.
Reports include endpoint and model identifiers and a prompt hash. Review them
before sharing. Credentials, raw prompts and generated text are omitted.

## Compare and gate

Repeat the same workload after your change with `--output candidate.json`.
Compare both reports with the following command.

```bash
servescope compare baseline.json candidate.json \
  --max-p95-regression 15 \
  --max-ttft-regression 10 \
  --max-error-rate 1
```

The defaults allow a 15% increase in p95 latency and 10% in p95 TTFT. The
absolute error rate may reach 1% in each level of either report. The comparison
prints `PERFORMANCE: PASS` on success or `PERFORMANCE: BLOCKED` if a threshold
fails, workloads differ, or a level has no successful requests.

| Exit code | `bench` | `compare` |
| --- | --- | --- |
| 0 | Every request succeeded | All thresholds passed |
| 1 | At least one request failed | Comparison blocked |
| 2 | Invalid input, credential or output path | Invalid or unreadable reports |

Model and endpoint may differ intentionally, so this also compares compatible
serving endpoints. For CI, use `--format json` and the
[local GitHub Action or GitLab example](docs/ci.md).

## What the CLI measurements mean

- Streaming TTFT starts at request dispatch and ends at the first nonempty text
  delta, excluding role/usage metadata. Streams must end with `[DONE]`.
- Latency covers each dispatched request through completion; local worker-queue
  wait is excluded. Concurrency levels run sequentially without warmup or retries.
- Percentiles use successful requests only. Failures remain in the error rate.
- Output token throughput uses provider-reported completion tokens divided by the
  level's wall time. It is unavailable if any successful request lacks usage.
- The CLI sends a repeated prompt with temperature zero. It does not assess output
  quality, estimate missing tokens, or claim statistical significance.

[Measurement contract and SDK usage](docs/benchmark-contract.md) explains report
compatibility, limitations and how to interpret results.

## Application overview

The existing Docker application adds provider selection, YAML suite grids,
persisted traces, estimated costs, a dashboard and Prometheus metrics. Its OpenAI,
Anthropic, Ollama, compatible-endpoint and echo backends remain available. CLI
reports currently use a separate measurement contract; dashboard import is planned.

PostgreSQL stores request traces and metrics. Benchmark runs live in API memory
and disappear on restart. Save CLI reports for repeatable comparisons. The
application retains inferX database names for compatibility. Compose uses the
project name `servescope` to keep new volumes separate from other projects.

[Run the local Qwen application](#quick-start-real-local-qwen), read the
[roadmap](ROADMAP.md), or [contribute](CONTRIBUTING.md).

## Architecture

```mermaid
flowchart LR
    CLI["CLI or Python SDK"] --> T["Compatible chat endpoint"]
    CLI --> J["JSON reports"] --> G["CI comparison"]
    U["Dashboard or API client"] -->|"REST or SSE"| A["FastAPI API"]
    A --> C["Allowlisted model catalog"]
    C --> F["Backend factory"]
    F --> O["OpenAI"]
    F --> N["Anthropic"]
    F --> Q["Ollama / local Qwen"]
    F --> X["Trusted OpenAI-compatible API"]
    F --> E["Offline echo backend"]
    A --> B["Async benchmark runner"]
    A --> D[("PostgreSQL")]
    B --> R["In-memory benchmark results"]
    A --> P["Prometheus metrics"]
```

The browser receives provider/model availability from `GET /models`. It never
receives API keys or arbitrary endpoint configuration. Selection is resolved
through the server-owned catalog before a backend is constructed.

## Supported Providers

This table applies to the Docker application. The standalone CLI speaks the
OpenAI-compatible text chat protocol.

| Provider | Example model | Credential | Intended use |
| --- | --- | --- | --- |
| Ollama | `qwen2.5:1.5b-instruct` | None | Real local development and full-app smoke testing |
| OpenAI | `gpt-4o-mini` | `OPENAI_API_KEY` | Hosted OpenAI inference |
| Anthropic | `claude-sonnet-4-6` | `ANTHROPIC_API_KEY` | Hosted Anthropic inference |
| OpenAI-compatible | Server-configured model ID | Optional provider key | One trusted compatible endpoint |
| Echo | `echo` | None | Deterministic offline development and CI |

Model availability is configuration-driven. A model may be visible but marked
unavailable until its provider credential or trusted endpoint is configured.

## Fast Start: Offline Echo

From the cloned folder, start Docker Desktop or Docker Engine with a recent
Compose v2 plugin supporting `up --wait`. Run these commands in a shell with
GNU Make. On Windows use WSL2 with Docker integration. The initial build needs
internet access for images and packages. Echo makes no model calls.

```bash
make env
make up-build
make migrate
make smoke
make bench
```

`make env` preserves existing settings. A fresh setup selects `echo::echo`.
The smoke test checks catalog discovery, generation, streaming, stored request
metrics and two benchmark cases. Look for `"status": "ok"` and `"benchmark_cases": 2`.
`make bench` submits the default suite and returns a run ID.

Open the [dashboard](http://localhost:3000) and try **Playground**, **Requests**,
**Benchmarks** and **Compare**. Run `make down` to stop the stack while keeping
database volumes. Services bind to localhost. Use only trusted local data.

| Service | URL |
| --- | --- |
| Dashboard | <http://localhost:3000> |
| API docs | <http://localhost:8000/docs> |
| API health | <http://localhost:8000/health> |
| Prometheus | <http://localhost:9090> |

## Quick Start: Real Local Qwen

To test without installing anything locally, open [Local Qwen benchmark](https://github.com/prkhunti/ServeScope/actions/workflows/qwen.yaml)
in GitHub Actions and select **Run workflow** on `main`. You need write access
to run it, or you can use your own fork with Actions enabled. The workflow runs
`qwen2.5:1.5b-instruct` through Ollama on the runner with cloud inference
disabled. It uses no hosted API keys. Regular push CI stays offline for inference.

The run checks the selected model on both synchronous and streamed responses,
reads back their traces and metrics, runs two benchmark cases and checks the
dashboard proxy, playground and benchmarks page. Timings depend on the runner.

### Prerequisites

- Docker Desktop or Docker Engine
- Docker Compose v2 (`docker compose`)
- `make`
- enough local disk and memory for the Qwen/Ollama model

The full application runs through Docker Compose. The standalone CLI above uses
host Python; application services retain their Docker setup.

Run the following from the root of a fresh ServeScope checkout.

```bash
make env
make qwen-up
make qwen-smoke
```

`make qwen-up` starts Ollama, downloads the local Qwen model on first use,
builds the full stack, and applies database migrations. Docker keeps the download in
a named volume. Ollama uses the internal network and leaves host port 11434 free.

The smoke test verifies model discovery, synchronous generation, SSE streaming,
request persistence, request metrics, and both synchronous and streaming
benchmark flows.

Stop the stack while keeping the downloaded model:

```bash
make qwen-down
```

Use `make down-v` only when you also want to delete local database, Redis, and
model volumes.

## Select A Provider And Model

The dashboard reads `GET /models` and sends the chosen provider/model pair with
inference and benchmark requests. The same selection is available through the
API. The following example uses the Qwen stack. For echo, set both provider
and model to `echo`.

```bash
curl -X POST http://localhost:8000/generate \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Explain time to first token in one sentence.",
    "provider": "ollama",
    "model": "qwen2.5:1.5b-instruct",
    "max_tokens": 64
  }'
```

For a hosted provider, put the server credential in `.env` and keep the
corresponding pair in `LLM_ALLOWED_MODELS`:

```dotenv
OPENAI_API_KEY=replace-with-your-key
ANTHROPIC_API_KEY=replace-with-your-key
LLM_ALLOWED_MODELS=openai::gpt-4o-mini,anthropic::claude-sonnet-4-6,echo::echo
```

To use one trusted OpenAI-compatible service:

```dotenv
OPENAI_COMPATIBLE_BASE_URL=https://provider.example/v1
OPENAI_COMPATIBLE_API_KEY=replace-with-your-key
LLM_ALLOWED_MODELS=openai_compatible::provider-model,echo::echo
```

After editing `.env`, run `make up` to recreate affected services. Include the
selected default in the allowlist. Requests cannot submit credentials or arbitrary
base URLs.

## Run A Benchmark

From the dashboard, open **Benchmarks**, choose a provider/model and workload
parameters, then start a run.

From the API with the echo stack running, submit the included default suite.

```bash
curl -X POST http://localhost:8000/benchmarks/run \
  -H "Content-Type: application/json" \
  -d '{"suite_file": "default.yaml"}'
```

Use `qwen_smoke.yaml` for local Qwen. The other bundled suites target hosted
OpenAI models and can incur charges. Review each YAML file before running it.

Substitute the returned IDs below. Wait for `completed` before requesting results
or comparing two runs.

```bash
curl http://localhost:8000/benchmarks/{run_id}
curl http://localhost:8000/benchmarks/{run_id}/results
curl "http://localhost:8000/benchmarks/compare?ids={run_id_1},{run_id_2}"
```

Prebuilt suites live in `configs/benchmark_suites/`:

| Suite | Focus |
| --- | --- |
| `default.yaml` | Small baseline run |
| `qwen_smoke.yaml` | Fast real-model system verification |
| `concurrency_scaling.yaml` | Tail latency and throughput under concurrency |
| `streaming_vs_sync.yaml` | Streaming versus non-streaming behavior |
| `prompt_length_sensitivity.yaml` | Prompt-length impact |
| `output_length_sensitivity.yaml` | Output-length impact |
| `model_comparison.yaml`, `model_comparison_large.yaml` | Compare two hosted model configurations |
| `batching_tradeoff.yaml` | Concurrency tradeoffs relevant to batching |

## Environment Variables

Run `make env` to create `.env` at the project root. Make loads it explicitly.
Compose supplies `DATABASE_URL`, `REDIS_URL` and `NEXT_PUBLIC_API_URL` using
internal service names. For the CLI, pass options directly as shown above.

| Variable | Required | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | Yes | Default provider when a request omits a selection |
| `LLM_MODEL` | Yes | Default provider-specific model ID |
| `LLM_ALLOWED_MODELS` | Yes | Comma-separated `provider::model` allowlist |
| `LLM_REQUEST_TIMEOUT_S` | No | Provider request timeout |
| `OPENAI_API_KEY` | For OpenAI | Server-side OpenAI credential |
| `ANTHROPIC_API_KEY` | For Anthropic | Server-side Anthropic credential |
| `OLLAMA_BASE_URL` | For Ollama | Trusted Ollama endpoint |
| `OPENAI_COMPATIBLE_BASE_URL` | For compatible API | Trusted compatible endpoint |
| `OPENAI_COMPATIBLE_API_KEY` | Provider-dependent | Compatible endpoint credential |
| `QWEN_MODEL` | No | Override with `make qwen-up QWEN_MODEL=...` and use the same override for smoke tests. Add the model to the allowlist first. |
| `DEBUG` | No | Enables debug logging when `true` |

Never commit `.env`, API keys, credentials, private endpoints, proprietary
prompts, private datasets, or benchmark outputs containing sensitive data.

## Development And Quality Checks

For SDK development, activate the Python environment and run the focused suite.

```bash
python -m pip install -e ".[sdk-dev]"
python -m pytest tests/unit/test_servescope_sdk.py
python -m ruff check packages/servescope tests/unit/test_servescope_sdk.py
python -m mypy --follow-imports=silent packages/servescope
```

Use the development overlay for FastAPI reloads and Next.js hot module
replacement:

```bash
make dev-build
make dev-up
make migrate
make dev-logs
```

Stop development services with `make dev-down`. The following checks run inside
the API container of a running stack.

```bash
make test
make test-unit
make test-integration
make test-eval
make lint
make typecheck
```

Start the base or Qwen stack before running those targets. `make test` uses the
offline test backend and requires no hosted-provider credentials.

GitHub Actions validates the base, development, and local-LLM Compose
configurations; builds the API and dashboard images; and runs pytest, Ruff, and
mypy.

Run `make help` for the complete command list.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| CLI command missing | Activate the environment used for installation or run `python -m servescope --help`. |
| Invalid report or exit 2 | Use new output names and check that both input reports are readable. |
| CLI shows failed requests | Verify the chat URL, model, credentials and streaming support. Try `--no-stream` on both reports. |
| Stack cannot start | Check `docker compose version` and free ports 3000, 8000, 5433, 6379 and 9090. Ollama stays inside Docker. |
| Missing traces | Run `make migrate`, check `make logs-api` and repeat `make smoke`. |
| Model unavailable | Check `GET /models`, the allowlist and `make qwen-logs` for local downloads. |

## Repository Structure

```text
ServeScope/
├── .github/                    # CI workflows, comparison action and templates
├── alembic/                    # database migrations
├── apps/
│   ├── api/                    # FastAPI routes, settings, DB, middleware
│   └── dashboard/              # Next.js dashboard
├── configs/
│   ├── benchmark_suites/       # repeatable benchmark definitions
│   └── model_profiles/         # display and cost metadata
├── docs/
│   ├── architecture/           # system and provider architecture
│   └── decisions/              # architecture decision records
├── examples/                   # automatic demo and synthetic chat server
├── infra/
│   ├── docker/                 # API/dashboard images and Prometheus config
│   ├── docker-compose.yaml     # base stack and local-LLM profile
│   └── docker-compose.dev.yaml # hot-reload overlay
├── packages/
│   ├── benchmarks/             # suite loading, execution, aggregation
│   ├── metrics/                # persistence helpers
│   ├── scheduler/              # request lifecycle timing
│   ├── schemas/                # shared typed contracts
│   ├── servescope/             # standalone SDK, CLI, reports and statistics
│   └── serving/                # model catalog, factory, provider backends
├── scripts/                    # end-to-end smoke checks
├── tests/                      # unit, integration, and evaluation tests
├── Makefile                    # Docker-only developer commands
└── pyproject.toml              # Python dependencies and tool configuration
```

## Architecture Notes

- [Benchmark contract and Python example](docs/benchmark-contract.md)
- [CI examples for GitHub and GitLab](docs/ci.md)
- [Provider-neutral LLM architecture](docs/architecture/llm-providers.md)
- [Provider-neutral serving decision](docs/decisions/0001-provider-neutral-serving.md)

## Status And Limitations

- For compatibility the application API uses total latency in synchronous
  benchmark TTFT fields. The results dashboard excludes those cases from
  streaming TTFT, and the standalone CLI reports unavailable values as `n/a`.
- Alpha software. Measurement contracts may change before a stable release.
- The CLI currently targets text chat completions. Native Anthropic/Ollama CLI
  adapters, warmups, repeats, statistical comparisons and dashboard import are planned.
- The Qwen profile exercises real local inference. Its performance depends on your hardware.
- Echo simulates latency and token counts. Use it for functional checks only.
- Cost estimates use local model-profile metadata. Check provider invoices for actual charges.
- Hosted-provider results depend on model versions, quotas, rate limits,
  endpoint location, and network conditions.
- Authentication, authorization, multi-tenancy, distributed workers, workload
  isolation, and production deployment hardening are outside the current scope.
- Redis is included for future queue/cache experiments; request traces
  use PostgreSQL and benchmark runs use process memory.

## Project Policies

Issues and pull requests are welcome. See the [contribution guide](CONTRIBUTING.md)
and [starter tasks](docs/contributor-backlog.md).

- [Contributing](CONTRIBUTING.md)
- [Code of conduct](CODE_OF_CONDUCT.md)
- [Roadmap](ROADMAP.md)
- [Changelog](CHANGELOG.md)
- [Security policy](SECURITY.md)
- [MIT License](LICENSE)

## Maintainer

Maintained by [Prakash Khunti](https://github.com/prkhunti).
