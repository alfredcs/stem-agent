# Environmental workflow evaluation

This benchmark evaluates **validation policy**, using the production `ExecutionEngine`, `ValidatedWorkflowRuntime`, `MCPManager`, `StemAgent` workflow hook, and REST/A2A/AG-UI handlers. The domain implementation is in `examples/environmental/agent.mjs`. Numerical tools and planning are deterministic; no model API is called.

## Reproduce

From the repository or source supplement root, with Node.js >=22 and Python >=3.10:

```bash
npm ci --ignore-scripts --no-audit --no-fund
npm run build
LOG_LEVEL=silent node experiments/environmental/run.mjs --output /tmp/stem-environment-results
python3 experiments/environmental/analyze.py --input /tmp/stem-environment-results --figures
```

Analysis tables use Python's standard library. Figures additionally require Matplotlib and NumPy. Local loopback sockets are required. The benchmark takes no provider credentials. `--pilot` uses unused induction monitors, not evaluation monitors.

The recorded result directory is `results/final/`. Preserve it when reproducing by supplying `--output`. Expect **24,192 requests**, 144 task definitions, and complete three-route groups. Compare numerical outcomes and work counts, not timestamps, generated IDs, or latency. `protocol.json` defines all conditions, splits, and metrics; it was specified before the final run and was not externally preregistered.

## Data and evaluation

`data/provenance.json` records the EPA source URL, archive digest, monitor-selection rule, data-policy link, and per-file hashes. The subset contains 8,592 daily observations from 24 California monitors. Six monitors supply induction tasks, six calibration tasks, and twelve evaluation tasks. The primary scientific units are the 144 tasks and twelve monitor clusters; repeated routes do not create independent tasks.

`prepare_data.py` constructs frozen labels with Python Decimal arithmetic. The domain application does not import the labels. `evaluator.mjs` restricts replay evaluation to calibration tasks; held-out scoring separately checks numeric answers, units, identity, row provenance, and source versions.

To regenerate from an already downloaded archive:

```bash
python3 experiments/environmental/prepare_data.py --archive /path/to/daily_88101_2024.zip
```

The script rejects a changed upstream archive. It retains hourly-sample daily summaries with EPA Event Type `None`, blank pollutant-standard field, and local-condition concentration units. Tasks filter nonnegative values with >=75% daily coverage. The 10 ug/m3 exceedance threshold is a query parameter, not a regulatory or health decision.

The `data_revision` and `silent_corruption` offsets and other interventions are synthetic. Original EPA records are kept separate from these injected behaviors. The sample is not representative of every environmental service or population.

## Policies and limits

Seven policies share numerical tools and an execution-time capability check: no reuse, static reuse, relevance with replanning, a structural contract gate, unconditional replay, global invalidation, and dependency-scoped invalidation. The contract gate is a required-field/capability baseline inspired by contract-based systems; it does not reproduce SkillOps or ContractSkill in full.

The selective key includes the complete workflow, verifier version, calibration inputs, trusted scope, and declared dependency versions. Admission requires three distinct valid calibration inputs. Failed replay is not cached as admissible, and runtime failure revokes a record. The implementation is process-local and has no outage backoff or persistent admission store.

The eight conditions include undeclared payload corruption. Cached validation does not detect it, and selective replay returns 375 incorrect completed answers in the recorded workload. Unconditional replay returns no incorrect completed answers but refuses affected requests. All conditions and raw records are retained; no universal superiority or model-cost saving is claimed.

`analyze.py` reports descriptive paired monitor-bootstrap intervals. Sequential shared state, the fixed task order, and the convenience sample limit population inference. The setup report includes common induction even for policies that would not need it in a minimal deployment; measured steady-state work and setup are reported separately.

The official-SDK Streamable HTTP integration test is in the MCP-integration workspace. The environmental numerical tools themselves run locally through the MCP manager. The legacy A2A and AG-UI HTTP paths are tested for outcome agreement, not certified against an external protocol-conformance suite.
