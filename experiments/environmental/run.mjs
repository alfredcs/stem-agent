#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createServer } from "node:http";
import { createHash } from "node:crypto";
import express from "express";
import { restRouter, A2AHandler, AGUIHandler } from "@stem-agent/standard-interface";
import { createEnvironmentalAgent } from "../../examples/environmental/agent.mjs";
import { assess, calibrationVerifier } from "./evaluator.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const read = (name) => JSON.parse(fs.readFileSync(path.join(HERE, name), "utf8"));
const protocol = read("protocol.json"), provenance = read("data/provenance.json");
const observations = read("data/observations.json"), tasks = read("data/tasks.json"), oracle = read("data/oracle.json");
const pilot = process.argv.includes("--pilot");
const outIndex = process.argv.indexOf("--output");
const out = path.resolve(outIndex < 0 ? path.join(HERE, "results", pilot ? "pilot" : "final") : process.argv[outIndex + 1]);
fs.mkdirSync(out, { recursive: true });
for (const [name, expected] of Object.entries(provenance.files)) {
  const actual = createHash("sha256").update(fs.readFileSync(path.join(HERE, "data", name))).digest("hex");
  if (actual !== expected) throw new Error(`Dataset checksum mismatch: ${name}`);
}
const induction = tasks.filter((t) => t.split === "induction");
const validation = tasks.filter((t) => t.split === "validation");
// Pilot uses only the last three induction monitors, which were not used for extraction.
const evaluation = pilot ? induction.slice(9) : tasks.filter((t) => t.split === "evaluation");
const records = [], admissions = [], setupRecords = [];

async function invoke(base, route, task) {
  let endpoint, body;
  if (route === "rest") { endpoint = "/api/v1/chat"; body = { message: JSON.stringify(task), callerId: "researcher" }; }
  else if (route === "a2a_legacy") {
    endpoint = "/a2a"; body = { jsonrpc: "2.0", id: task.id, method: "tasks/send",
      params: { message: { role: "user", content: JSON.stringify(task) }, callerId: "researcher" } };
  } else { endpoint = "/ag-ui"; body = { message: JSON.stringify(task), threadId: "environmental-evaluation" }; }
  const start = performance.now();
  const response = await fetch(base + endpoint, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  });
  if (!response.ok) throw new Error(`HTTP ${response.status} at ${endpoint}`);
  const raw = await response.text();
  let normalized;
  if (route === "rest") normalized = JSON.parse(raw);
  else if (route === "a2a_legacy") {
    const rpc = JSON.parse(raw);
    if (rpc.error) throw new Error(JSON.stringify(rpc.error));
    normalized = rpc.result;
  } else {
    const events = raw.split("\n").filter((line) => line.startsWith("data: "))
      .map((line) => JSON.parse(line.slice(6)));
    if (events[0]?.type !== "RUN_STARTED") throw new Error("Missing AG-UI start event");
    const final = events.findLast((e) => e.type === "RUN_FINISHED");
    if (!final) throw new Error("Missing AG-UI finish event");
    // AG-UI carries the workflow status in an emitted state snapshot.
    const terminal = events.findLast((e) => e.type === "STATE_SNAPSHOT" && e.snapshot?.workflowStatus);
    if (!terminal) throw new Error("AG-UI omitted terminal workflow status");
    normalized = { status: terminal.snapshot.workflowStatus, content: final.result };
  }
  return { normalized, httpMs: performance.now() - start };
}

for (const policy of protocol.policies) {
  for (const scenario of protocol.scenarios) {
    let judge;
    const application = await createEnvironmentalAgent({
      observations, sourceHash: provenance.source_archive_sha256, inductionTasks: induction,
      validationTasks: validation, verifier: { version: "epa-decimal-oracle-v1", evaluate: (...args) => judge.evaluate(...args) },
      policy,
    });
    const { agent, handler, server } = application;
    judge = calibrationVerifier(validation, oracle, provenance.source_archive_sha256, server);
    const app = express();
    app.use(express.json());
    app.use(restRouter({ agent }));
    app.use(new A2AHandler(agent).createRouter());
    app.use(new AGUIHandler(agent).createRouter());
    const http = createServer(app);
    await new Promise((resolve, reject) => { http.once("error", reject); http.listen(0, "127.0.0.1", resolve); });
    const base = `http://127.0.0.1:${http.address().port}`;
    try {
      // Setup costs are retained separately; they are never hidden in steady-state metrics.
      for (const kind of protocol.task_families) {
        await invoke(base, "rest", induction.filter((t) => t.kind === kind)[3]);
      }
      setupRecords.push({
        policy, scenario, inductionToolCalls: 27,
        warmup: structuredClone(handler.history), totalSetupToolCalls: server.calls.length,
      });
      for (let index = 0; index < evaluation.length; index++) {
        const task = evaluation[index];
        const changeIndex = pilot ? 3 : protocol.change_after_task_index;
        const changed = index >= changeIndex;
        server.configure({
          epoch: scenario === "unrelated_change" ? Math.floor(index / (pilot ? 3 : 12)) : 0,
          schemaV2: scenario === "schema_change" && changed,
          revised: scenario === "data_revision" && changed,
          denied: scenario === "permission_revoked" && changed,
          outage: scenario === "tool_outage" && changed,
          silent: scenario === "silent_corruption" && changed,
        });
        if (scenario === "wrong_workflow" && index === changeIndex) {
          const wrong = structuredClone(handler.candidates.get("mean"));
          wrong.plan.steps[2].toolName = "summarize_peak";
          handler.candidates.set("mean", wrong);
        }
        for (const route of protocol.routes) {
          const { normalized, httpMs } = await invoke(base, route, task);
          const audit = handler.history.at(-1);
          if (audit.taskId !== task.id) throw new Error("Request/audit mismatch");
          if ((normalized.status === "completed") !== audit.executionSuccess) {
            throw new Error("Adapter changed the terminal workflow status");
          }
          // Agreement is scored on what crossed HTTP, not the server's internal trace.
          const wireResult = typeof normalized.content === "string"
            ? JSON.parse(normalized.content) : normalized.content;
          records.push({
            policy, scenario, route, taskIndex: index, taskId: task.id, station: task.inputs.station,
            kind: task.kind, changed, ...audit, result: wireResult,
            executionSuccess: normalized.status === "completed", httpMs,
            ...assess(task, normalized, oracle, provenance.source_archive_sha256, {
              revised: server.state.revised, unavailable: server.state.denied || server.state.outage,
            }),
          });
        }
      }
      admissions.push({ policy, scenario, records: handler.validator?.records() ?? [] });
      console.log(JSON.stringify({ policy, scenario, requests: evaluation.length * protocol.routes.length }));
    } finally {
      http.closeAllConnections();
      await new Promise((resolve) => http.close(resolve));
      await agent.shutdown();
    }
  }
}
fs.writeFileSync(path.join(out, "raw.jsonl"), records.map((r) => JSON.stringify(r)).join("\n") + "\n");
fs.writeFileSync(path.join(out, "admissions.json"), JSON.stringify(admissions, null, 2) + "\n");
fs.writeFileSync(path.join(out, "setup.json"), JSON.stringify(setupRecords, null, 2) + "\n");
const sourcePaths = [
  "examples/environmental/agent.mjs", "experiments/environmental/prepare_data.py",
  "experiments/environmental/run.mjs", "experiments/environmental/evaluator.mjs",
  "experiments/environmental/analyze.py",
  "experiments/environmental/protocol.json", "packages/agent-core/src/skills/validated-workflows.ts",
  "packages/agent-core/src/execution/execution-engine.ts", "packages/agent-core/src/orchestrator.ts",
  "packages/standard-interface/src/rest/rest-router.ts", "packages/standard-interface/src/a2a/a2a-handler.ts",
  "packages/standard-interface/src/ag-ui/ag-ui-handler.ts", "package-lock.json",
];
const root = path.resolve(HERE, "../..");
fs.writeFileSync(path.join(out, "run.json"), JSON.stringify({
  recordedAt: new Date().toISOString(), pilot, node: process.version, platform: process.platform,
  requests: records.length, evaluationTasks: evaluation.length,
  sourceHashes: Object.fromEntries(sourcePaths.map((p) =>
    [p, createHash("sha256").update(fs.readFileSync(path.join(root, p))).digest("hex")])),
  dataHashes: provenance.files, modelCalls: 0,
  protocolVersions: { a2a: "local legacy tasks/send adapter", agui: "repository event schema", rest: "v1" },
}, null, 2) + "\n");
console.log(`Wrote ${records.length} requests to ${out}`);
