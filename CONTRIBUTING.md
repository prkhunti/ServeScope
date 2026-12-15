# Contributing to ServeScope

Issues and pull requests are welcome. Help with endpoint adapters, measurement
contracts, CI output, documentation or reproducible synthetic fixtures. Start with
the [roadmap](ROADMAP.md) and [starter tasks](docs/contributor-backlog.md).

## SDK and CLI

Use Python 3.12+ in a virtual environment:

```bash
python -m pip install -e ".[sdk-dev]"
python -m pytest tests/unit/test_servescope_sdk.py
python -m ruff check packages/servescope tests/unit/test_servescope_sdk.py
python -m mypy --follow-imports=silent packages/servescope
```

These tests require no services or paid requests. Application test fixtures live
under `tests/integration/` so standalone tests do not import database dependencies.

## Application

Use Docker Compose and `make test`, `make lint`, `make typecheck`. Existing model
backends remain under packages/serving; CLI adapters live under packages/servescope.
Changing shared statistics needs both legacy and standalone regression tests.

## Submit a focused change

Describe the user problem, expected behavior and measurement definition. Discuss
new protocols before implementation. Add synthetic failure cases, an example and
a changelog entry. In the PR, list checks actually run and remaining limitations.

Follow AGENTS.md and pyproject.toml. Contributions use the MIT license; only include
material you can redistribute. Do not equate local synthetic timings with model
benchmarks or low latency with good output quality. No response-time or merge
guarantee is implied. See SECURITY.md and CODE_OF_CONDUCT.md.
