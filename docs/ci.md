# Performance gates in CI

Install ServeScope from a reviewed checkout or built wheel until a package release
exists. Generate baseline/candidate JSON with the same workload and environment.
The local Action expects an installed CLI and never makes benchmark calls itself.

```yaml
- run: python -m pip install .
- uses: ./.github/actions/compare
  with:
    baseline: reports/baseline.json
    candidate: reports/candidate.json
```

This snippet assumes the ServeScope checkout and pre-existing reports. In another
repository, install the reviewed wheel and run `servescope compare` directly.
No `servescope-action@v1` publication is implied.

For GitLab, within the reviewed checkout:

```yaml
performance_gate:
  image: python:3.12-slim
  timeout: 10m
  script:
    - python -m pip install .
    - servescope compare reports/baseline.json reports/candidate.json --format json > comparison.json
  artifacts:
    when: always
    paths: [comparison.json]
```

Preserve nonzero exit status. Use protected baseline artifacts, control access to
endpoint metadata, and keep credentials out of reports. Missing/malformed reports
must fail the job. The supplied SDK CI uses synthetic tests, not a paid endpoint.
