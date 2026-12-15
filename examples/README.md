# Synthetic quickstart

After installing the package, run `python examples/demo.py` for an automated
loopback check. It uses a free port, exercises both gate outcomes, and cleans up
its reports. The following manual version leaves your reports available.

Start this endpoint in one terminal from the repository root.

```bash
python examples/mock_endpoint.py --port 8765 --delay-ms 10
```

In another terminal at the repository root, activate the same environment first.

```bash
servescope bench --base-url http://127.0.0.1:8765/v1 --model synthetic \
  --concurrency 1,2 --requests 10 --output baseline.json
servescope compare baseline.json baseline.json
```

Stop the endpoint with Ctrl+C. Restart it with `--delay-ms 100`, repeat the benchmark
with `--output candidate.json`, then compare:

```bash
servescope compare baseline.json candidate.json
```

The deliberately slower endpoint should block at the default thresholds. This is a
synthetic HTTP exercise; actual numbers depend on the host and are not LLM evidence.
Output files are never overwritten; choose a new filename for each run.
The example binds only to localhost and needs no model, key or database.
