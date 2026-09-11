# Supplement S1: Environmental workflow validation

This distribution accompanies **STEM Agent: Dependency-Scoped Validation of
Reusable Environmental Data Workflows**, by Alfred Shen and Aaron H. Shen.

It includes the complete source for the revised component suite and the
24,192-request deterministic environmental experiment. The exact component
counts are in `docs/paper/validation/summary.json`; experiment outcomes and work
counts are in `experiments/environmental/results/final/summary.json`.

## Reproduce

Requirements: Node.js >=22, npm, Python >=3.10, and permission to bind loopback
HTTP sockets. Dependency installation needs an npm registry connection or cache.
No model-provider account is required.

```bash
npm ci --ignore-scripts --no-audit --no-fund
python3 reproduce.py
```

`reproduce.py` checks every supplied checksum, builds the source, runs the full
workspace suite, reruns all environmental requests, and compares outcomes and
work counts with the recorded run. Generated IDs and timing are not acceptance
criteria. Fresh results go under `results/`; the supplied records are preserved.
Use `--tests-only` to omit the environmental rerun.

Figures are supplied. To regenerate the scientific heatmap, install Matplotlib
and NumPy, then run:

```bash
python3 experiments/environmental/analyze.py --input results/environmental --figures
```

## Contents

- `src/`, `shared/`, `packages/`, `domains/`: runtime, schemas, fixtures, and tests.
- `examples/environmental/`: executable domain application using the production engines and adapters.
- `experiments/environmental/`: protocol, attributed public EPA subset, independent labels, raw results, calibration records, and analysis.
- `.mcp.json` and selected `.claude/` files: sanitized fixtures required by artifact tests.
- `docs/paper/`: manuscript sources/exports, figures, declarations, and validation records.
- `SOURCE_REVISION`: baseline Git revision; `source-manifest.json` identifies the exact supplied source snapshot.
- `SHA256SUMS`: checksums of distributed files.

Installed dependencies, build caches, credentials, and unsupported historical
manuscript drafts are excluded. Compilation creates `dist/` outputs locally.
The official-SDK MCP test uses a local server, and the environmental tools use
archived observations. Neither run calls live model or environmental services.

## Interpretation and rights

The 144 held-out tasks come from twelve separate California monitors. Repeated
routes and injected scenarios are paired measurements, not independent samples.
The experiment measures deterministic computation, provenance, admission, and
work counts. It does not establish model accuracy, general protocol conformance,
or clinical/environmental decision validity. The complete results include silent
corruption failures and repeated replay during outages.

EPA attribution, source URL, archive digest, data-policy link, and redistribution
notes are in `experiments/environmental/data/provenance.json`. Synthetic offsets
and faults are labeled separately from original observations. No EPA endorsement
is implied. The STEM Agent software is licensed under the Apache License,
Version 2.0 (SPDX: Apache-2.0); the complete text is supplied in `LICENSE`.
Dependencies and third-party data retain their own terms.
