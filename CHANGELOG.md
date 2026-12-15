# Changelog

## Unreleased

- Add standalone endpoint benchmark and report-comparison CLI with Python SDK.
- Add bounded concurrency, streaming text TTFT, raw reports and regression gates.
- Preserve missing token usage and unobservable TTFT as null values.
- Share the existing percentile calculation with the standalone tool.
- Isolate application test fixtures so SDK tests run without database dependencies.
- Add synthetic endpoint, contribution policies, roadmap and CI examples.
- Add a self-contained CLI demo and a Docker echo smoke test.
- Package only the standalone SDK and isolate local Compose services under ServeScope.
- Update the dashboard to Next.js 16 and React 19, fix result polling, and show TTFT for streaming cases.
