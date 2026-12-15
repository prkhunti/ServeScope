# ServeScope contributor guidance

ServeScope benchmarks LLM endpoints and gates performance regressions.
Follow the portfolio-wide Python, package and test conventions.

- The standalone SDK and CLI support host Python 3.12+ with `.[sdk-dev]`.
- Keep API/dashboard/database services Docker-first; use existing Make targets.
- Preserve existing rename changes and database compatibility.
- Keep SDK imports independent of application services and provider SDKs.
- Never report missing usage or unobservable TTFT as measured zero.
- Keep failed requests in error counts and reject incomplete comparisons.
- Do not publish invented benchmark numbers, model rankings or adoption claims.
- Welcome contributions with synthetic tests, scoped examples and honest limitations.
- Do not commit credentials, private endpoints, prompts or sensitive measurements.
