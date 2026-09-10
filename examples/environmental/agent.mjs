/**
 * Environmental workflow application using the production execution engine,
 * MCP manager, workflow validator, StemAgent, and gateway adapters.
 * No model or task-label file is imported here.
 */
import { randomUUID } from "node:crypto";
import { Ajv } from "ajv";
import {
  StemAgent, ExecutionEngine, AgentCoreConfigSchema, ValidatedWorkflowRuntime,
  workflowFromTraces, digest, NoOpLLMClient,
} from "@stem-agent/agent-core";
import { MCPManager, BaseMCPServer } from "@stem-agent/mcp-integration";
import {
  MemoryManager, EpisodicMemory, InMemoryEpisodicStore, SemanticMemory, InMemorySemanticStore,
  ProceduralMemory, InMemoryProceduralStore, UserContextManager, InMemoryUserContextStore,
  NoOpEmbeddingProvider,
} from "@stem-agent/memory-system";
import { z } from "zod";

export const TaskSchema = z.object({
  id: z.string().min(1), kind: z.enum(["mean", "peak", "exceedance"]),
  inputs: z.object({
    station: z.string().regex(/^\d{2}-\d{3}-\d{4}-\d+$/),
    month: z.string().regex(/^2024-(01|04|07|10)$/),
    threshold: z.number().finite(),
  }).strict(),
});
export const INPUT_SCHEMA = {
  type: "object", properties: {
    station: { type: "string", pattern: "^\\d{2}-\\d{3}-\\d{4}-\\d+$" },
    month: { type: "string", pattern: "^2024-(01|04|07|10)$" }, threshold: { type: "number" },
  }, required: ["station", "month", "threshold"], additionalProperties: false,
};
export const POLICIES = [
  "no_reuse", "static", "relevance_replan", "contract_gate",
  "replay_always", "replay_global", "replay_selective",
];
const KINDS = ["mean", "peak", "exceedance"];
const toolId = (name) => `environment/${name}`;
const objectSchema = (properties, required = Object.keys(properties)) =>
  ({ type: "object", properties, required, additionalProperties: false });

export function createMemory() {
  const embedding = new NoOpEmbeddingProvider();
  return new MemoryManager({
    episodic: new EpisodicMemory(new InMemoryEpisodicStore(), embedding),
    semantic: new SemanticMemory(new InMemorySemanticStore(), embedding),
    procedural: new ProceduralMemory(new InMemoryProceduralStore(), embedding),
    userContext: new UserContextManager(new InMemoryUserContextStore()),
  });
}

export class EnvironmentalServer extends BaseMCPServer {
  constructor(observations, sourceHash) {
    super({ name: "environment", transport: "stdio", args: [], env: {}, capabilities: [], autoConnect: true });
    this.observations = observations;
    this.sourceHash = sourceHash;
    this.state = { epoch: 0, schemaV2: false, revised: false, denied: false, outage: false, silent: false };
    this.calls = [];
    this.ajv = new Ajv({ strict: true });
    this.validators = new Map();
  }
  configure(state) { this.state = { ...this.state, ...state }; }
  schema(name) {
    if (name === "read_daily") return objectSchema({ station: { type: "string" }, month: { type: "string" } });
    if (name === "normalize") return objectSchema({ bundle: { type: "object" } });
    const field = name === "summarize_mean" && this.state.schemaV2 ? "observations" : "records";
    return objectSchema({
      [field]: { type: "object" }, threshold: { type: "number" },
    });
  }
  listTools() {
    return super.listTools().map((tool) => ({ ...tool, inputSchema: this.schema(tool.name) }));
  }
  environment() {
    const versions = Object.fromEntries(this.listTools().map((tool) =>
      [`tool:${toolId(tool.name)}`, digest(tool.inputSchema)]));
    versions["source:epa"] = `${this.sourceHash}:${this.state.revised ? "controlled-plus2" : "original"}`;
    versions["tool:unrelated/weather"] = `weather-${this.state.epoch}`;
    versions["policy:quality"] = "coverage75-nonnegative-v1";
    return {
      scope: "public-epa-research",
      versions,
      allowedTools: this.listTools().filter((tool) => !(this.state.denied && tool.name === "read_daily"))
        .map((tool) => toolId(tool.name)),
    };
  }
  async executeTool(name, args) {
    this.calls.push({ name });
    const schema = this.schema(name);
    const key = digest(schema);
    if (!this.validators.has(key)) this.validators.set(key, this.ajv.compile(schema));
    const validate = this.validators.get(key);
    if (!validate(args)) return { toolName: name, success: false, data: null, error: this.ajv.errorsText(validate.errors) };
    if (this.state.denied && name === "read_daily") return {
      toolName: name, success: false, data: null, error: "Permission denied",
    };
    return super.executeTool(name, args);
  }
  async initialize() {
    this.registerTool("read_daily", "Read archived EPA daily PM2.5 observations", [], async ({ station, month }) => {
      if (this.state.outage) throw new Error("Injected service outage");
      const rows = this.observations.filter((r) => r.station === station && r.date.startsWith(month));
      if (!rows.length) throw new Error("No station/month observations");
      const delta = this.state.revised || this.state.silent ? 2 : 0;
      // A declared source revision also changes display units; normalization must preserve meaning.
      const scale = this.state.revised ? 0.001 : 1;
      return {
        station, month, source: this.sourceHash, revision: this.state.revised ? "controlled-plus2" : "original",
        unit: this.state.revised ? "mg/m3" : "ug/m3",
        rows: rows.map((r) => ({
          id: r.row_id, value: (r.value + delta) * scale, coverage: r.coverage,
          originallyNonnegative: r.value >= 0,
        })),
      };
    });
    this.registerTool("normalize", "Normalize units and retain observations with >=75% daily coverage", [], async ({ bundle }) => {
      if (!["ug/m3", "mg/m3"].includes(bundle.unit)) throw new Error("Unknown concentration unit");
      return {
        ...bundle, unit: "ug/m3",
        rows: bundle.rows.filter((r) => r.coverage >= 75 && r.originallyNonnegative)
          .map((r) => ({ ...r, value: r.value * (bundle.unit === "mg/m3" ? 1000 : 1) })),
      };
    });
    for (const kind of KINDS) {
      this.registerTool(`summarize_${kind}`, `Compute ${kind} and attach observation provenance`, [], async (args) => {
        const bundle = args.records ?? args.observations;
        if (!bundle.rows.length) throw new Error("No qualifying observations");
        const numbers = bundle.rows.map((r) => r.value);
        const value = kind === "mean" ? numbers.reduce((a, b) => a + b, 0) / numbers.length
          : kind === "peak" ? Math.max(...numbers) : numbers.filter((v) => v > args.threshold).length;
        return {
          kind, station: bundle.station, month: bundle.month, value: Math.round(value * 1e6) / 1e6,
          unit: kind === "exceedance" ? "days" : "ug/m3",
          count: numbers.length, row_ids: bundle.rows.map((r) => r.id).sort(),
          source: bundle.source, revision: bundle.revision,
        };
      });
    }
  }
}

/** A deterministic schema-aware planner: no model capability is claimed. */
export function compilePlan(kind, tools) {
  const summary = tools.find((t) => t.name === `summarize_${kind}`);
  if (!summary) throw new Error("Unsupported workflow kind");
  const field = Object.hasOwn(summary.inputSchema.properties, "observations") ? "observations" : "records";
  return {
    goal: `Compute ${kind} for an EPA monitor and month`,
    steps: [
      { stepId: 1, actionType: "tool_call", serverName: "environment", toolName: "read_daily",
        description: "Retrieve observations", toolArguments: { station: { $input: "station" }, month: { $input: "month" } },
        dependsOn: [], estimatedConfidence: 1 },
      { stepId: 2, actionType: "tool_call", serverName: "environment", toolName: "normalize",
        description: "Normalize and filter", toolArguments: { bundle: { $step: "1" } },
        dependsOn: [1], estimatedConfidence: 1 },
      { stepId: 3, actionType: "tool_call", serverName: "environment", toolName: `summarize_${kind}`,
        description: "Aggregate with provenance",
        toolArguments: { [field]: { $step: "2" }, threshold: { $input: "threshold" } },
        dependsOn: [2], estimatedConfidence: 1 },
    ], estimatedTotalConfidence: 1, parallelGroups: [[1], [2], [3]],
  };
}

export class EnvironmentalWorkflowHandler {
  constructor({ engine, server, policy, candidates, validationTasks, verifier }) {
    if (!POLICIES.includes(policy)) throw new Error(`Unknown policy: ${policy}`);
    Object.assign(this, { engine, server, policy, candidates, validationTasks, verifier });
    const policyName = { replay_always: "always", replay_global: "global", replay_selective: "selective" }[policy];
    this.validator = policyName ? new ValidatedWorkflowRuntime(engine, policyName) : undefined;
    this.history = [];
  }
  replaceCandidate(kind) {
    const old = this.candidates.get(kind);
    const plan = compilePlan(kind, this.server.listTools());
    const next = { ...old, plan, id: digest({ kind, plan }).slice(0, 24) };
    this.candidates.set(kind, next);
    return next;
  }
  async process(taskId, message, principal) {
    const started = performance.now();
    const beforeCalls = this.server.calls.length;
    let raw = message.content;
    if (typeof raw === "string") {
      try { raw = JSON.parse(raw); } catch { raw = null; }
    }
    const parsed = TaskSchema.safeParse(raw);
    if (!parsed.success) return {
      id: randomUUID(), status: "failed", content: JSON.stringify({ error: "Invalid environmental task" }),
      metadata: { taskId, phase: "execution", decision: "invalid_input" },
    };
    const task = parsed.data;
    const environment = this.server.environment();
    if (principal) {
      environment.scope = principal.id;
      environment.allowedTools = environment.allowedTools.filter((tool) =>
        principal.permissions.includes("*") || principal.permissions.includes(`tool:${tool}`));
    }
    let candidate = this.candidates.get(task.kind);
    let plan = candidate.plan;
    let planned = 0, validationCases = 0, reused = false, decision = this.policy, result;
    if (this.policy === "no_reuse") {
      plan = compilePlan(task.kind, this.server.listTools()); planned++;
    } else if (this.policy === "contract_gate") {
      // Published-contract-inspired structural check, not a reproduction of SkillOps.
      const structurallyValid = plan.steps.every((s) => {
        const tool = this.server.listTools().find((t) => t.name === s.toolName);
        return tool && tool.inputSchema.required.every((key) => Object.hasOwn(s.toolArguments, key));
      });
      if (!structurallyValid) { candidate = this.replaceCandidate(task.kind); plan = candidate.plan; planned++; }
    }
    if (this.validator) {
      const run = async () => this.validator.run(candidate, task, environment,
        this.validationTasks.filter((t) => t.kind === task.kind).slice(0, 3), this.verifier);
      let outcome = await run();
      validationCases += outcome.validationCases;
      if (outcome.decision === "validation_failed") {
        // Explicit repair uses the same deterministic planner as no-reuse, followed by new validation.
        candidate = this.replaceCandidate(task.kind); planned++;
        outcome = await run(); validationCases += outcome.validationCases;
      }
      ({ result, decision, reused } = outcome);
    } else {
      result = await this.engine.execute(plan, undefined, undefined, {
        inputs: task.inputs, allowedTools: environment.allowedTools, learn: false,
      });
      reused = this.policy !== "no_reuse";
      if (!result.success && ["relevance_replan", "contract_gate"].includes(this.policy)) {
        plan = this.replaceCandidate(task.kind).plan; planned++;
        result = await this.engine.execute(plan, undefined, undefined, {
          inputs: task.inputs, allowedTools: environment.allowedTools, learn: false,
        });
        decision = "replanned";
      }
    }
    const record = {
      taskId: task.id, decision, reused, planned, validationCases,
      toolCalls: this.server.calls.length - beforeCalls,
      executionSuccess: result.success, result: result.finalResult ?? null,
      steps: result.stepResults.map(({ stepId, success, status, toolName, error }) =>
        ({ stepId, success, status, toolName, error })),
      elapsedMs: performance.now() - started,
    };
    this.history.push(record);
    return {
      id: randomUUID(), status: result.success ? "completed" : "failed",
      content: JSON.stringify(result.finalResult ?? { error: "Workflow execution failed" }),
      metadata: { taskId, phase: "execution", ...record },
    };
  }
}

export async function createEnvironmentalAgent({ observations, sourceHash, inductionTasks, validationTasks, verifier, policy }) {
  const server = new EnvironmentalServer(observations, sourceHash);
  const mcp = new MCPManager({
    configs: [{ name: "environment", transport: "stdio", args: [], env: {}, capabilities: [], autoConnect: true }],
    serverFactory: async () => server,
  });
  await mcp.connectAll();
  const memory = createMemory();
  const config = AgentCoreConfigSchema.parse({ maxExecutionRetries: 0 });
  const engine = new ExecutionEngine(mcp, memory, config);
  const candidates = new Map();
  for (const kind of KINDS) {
    const plan = compilePlan(kind, server.listTools());
    const samples = [];
    for (const task of inductionTasks.filter((t) => t.kind === kind).slice(0, 3)) {
      const result = await engine.execute(plan, undefined, undefined, { inputs: task.inputs, learn: false });
      samples.push({ task, trace: { inputs: task.inputs, plan, result } });
    }
    candidates.set(kind, workflowFromTraces(kind, samples, INPUT_SCHEMA, ["source:epa", "policy:quality"]));
  }
  const handler = new EnvironmentalWorkflowHandler({ engine, server, policy, candidates, validationTasks, verifier });
  const agent = new StemAgent(config, mcp, memory, undefined, {
    workflowHandler: handler, llmClient: new NoOpLLMClient(),
  });
  await agent.initialize();
  return { agent, handler, server, engine };
}
