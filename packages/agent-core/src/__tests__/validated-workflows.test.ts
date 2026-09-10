import { describe, it, expect, vi } from "vitest";
import { ValidatedWorkflowRuntime, workflowFromTraces, digest } from "../skills/validated-workflows.js";
import type { WorkflowDefinition, WorkflowEnvironment, WorkflowTask } from "../skills/validated-workflows.js";
import { ExecutionEngine } from "../execution/execution-engine.js";
import { AgentCoreConfigSchema } from "../config.js";
import { createMockMCP, createMockMemory } from "./helpers.js";

const task = (id: string, x = 4): WorkflowTask => ({ id, kind: "square", inputs: { x } });
const cases = [task("validation-1", 1), task("validation-2", 2), task("validation-3", 3)];
const definition: WorkflowDefinition = {
  id: "square", kind: "square", dependencies: ["data:numbers"], sourceTaskIds: ["training"],
  inputSchema: { type: "object", properties: { x: { type: "number" } }, required: ["x"], additionalProperties: false },
  plan: {
    goal: "Square the input", estimatedTotalConfidence: 1, parallelGroups: [[1]],
    steps: [{
      stepId: 1, actionType: "tool_call", description: "Square", serverName: "math", toolName: "square",
      toolArguments: { x: { $input: "x" } }, dependsOn: [], estimatedConfidence: 1,
    }],
  },
};
const env: WorkflowEnvironment = {
  scope: "public", versions: { "tool:math/square": "v1", "data:numbers": "v1", irrelevant: "v1" },
  allowedTools: ["math/square"],
};
const verifier = { version: "oracle-v1", evaluate: (t: WorkflowTask, r: { finalResult?: unknown }) => r.finalResult === Number(t.inputs.x) ** 2 };
function setup(policy: "selective" | "global" | "always" = "selective") {
  const callTool = vi.fn(async (toolName: string, args: Record<string, unknown>) =>
    ({ toolName, success: true, data: Number(args.x) ** 2 }));
  const engine = new ExecutionEngine(createMockMCP({ callTool }), createMockMemory(),
    AgentCoreConfigSchema.parse({ maxExecutionRetries: 0 }));
  return { runtime: new ValidatedWorkflowRuntime(engine, policy), callTool, engine };
}

describe("dependency-scoped workflow validation", () => {
  it("shares a validation record across requests and unrelated version changes", async () => {
    const { runtime, callTool } = setup();
    const first = await runtime.run(definition, task("first"), env, cases, verifier);
    const second = await runtime.run(definition, task("second"), {
      ...env, versions: { ...env.versions, irrelevant: "v2" },
    }, cases, verifier);
    expect(first.validationCases).toBe(3);
    expect(second.reused).toBe(true);
    expect(second.validationCases).toBe(0);
    expect(callTool).toHaveBeenCalledTimes(5);
    expect(second.result.finalResult).toBe(16);
  });

  it.each(["tool:math/square", "data:numbers"])("revalidates when dependency %s changes", async (key) => {
    const { runtime } = setup();
    await runtime.run(definition, task("first"), env, cases, verifier);
    const changed = await runtime.run(definition, task("second"),
      { ...env, versions: { ...env.versions, [key]: "v2" } }, cases, verifier);
    expect(changed.validationCases).toBe(3);
    expect(changed.reused).toBe(false);
  });

  it("includes verifier, scope, and validation set in the key", async () => {
    const { runtime } = setup();
    await runtime.run(definition, task("a"), env, cases, verifier);
    for (const [environment, tests, judge] of [
      [{ ...env, scope: "other" }, cases, verifier],
      [env, cases.map((t) => ({ ...t, id: `${t.id}-new` })), verifier],
      [env, cases, { ...verifier, version: "v2" }],
    ] as const) {
      expect((await runtime.run(definition, task("b"), environment, tests, judge)).validationCases).toBe(3);
    }
  });

  it("denies revoked capabilities before replay or execution", async () => {
    const { runtime, callTool } = setup();
    await runtime.run(definition, task("a"), env, cases, verifier);
    callTool.mockClear();
    const result = await runtime.run(definition, task("b"), { ...env, allowedTools: [] }, cases, verifier);
    expect(result.decision).toBe("denied");
    expect(callTool).not.toHaveBeenCalled();
  });

  it("does not admit incorrect candidates despite successful tool calls", async () => {
    const { runtime, callTool } = setup();
    callTool.mockImplementation(async (toolName) => ({ toolName, success: true, data: 999 }));
    const result = await runtime.run(definition, task("a"), env, cases, verifier);
    expect(result.decision).toBe("validation_failed");
    expect(result.record?.cases.every((c) => c.executionSuccess && !c.accepted)).toBe(true);
    expect(callTool).toHaveBeenCalledTimes(3);
  });

  it("rejects training/evaluation leakage and invalid or unrelated inputs", async () => {
    const { runtime, callTool } = setup();
    await expect(runtime.run(definition, task("a"), env, [task("training"), ...cases.slice(1)], verifier)).rejects.toThrow("non-training");
    expect((await runtime.run(definition, { ...task("b"), kind: "other" }, env, cases, verifier)).decision).toBe("unmatched");
    expect((await runtime.run(definition, { ...task("b"), inputs: { x: "bad" } }, env, cases, verifier)).decision).toBe("invalid_input");
    expect(callTool).not.toHaveBeenCalled();
  });

  it("global invalidation and unconditional replay are distinct baselines", async () => {
    for (const policy of ["global", "always"] as const) {
      const { runtime } = setup(policy);
      await runtime.run(definition, task("a"), env, cases, verifier);
      const second = await runtime.run(definition, task("b"), { ...env, versions: { ...env.versions, irrelevant: "v2" } }, cases, verifier);
      expect(second.validationCases).toBe(3);
    }
  });

  it("extracts an executable plan only from consistent distinct successful traces", async () => {
    const { engine } = setup();
    const samples = await Promise.all([1, 2, 3].map(async (x) => ({
      task: task(`source-${x}`, x), trace: {
        inputs: { x }, plan: definition.plan,
        result: await engine.execute(definition.plan, undefined, undefined, { inputs: { x }, learn: false }),
      },
    })));
    const extracted = workflowFromTraces("square", samples, definition.inputSchema, definition.dependencies);
    expect(extracted.plan.steps[0].toolArguments).toEqual({ x: { $input: "x" } });
    expect(extracted.sourceTaskIds).toHaveLength(3);
    samples[0].trace.result.success = false;
    expect(() => workflowFromTraces("square", samples, definition.inputSchema, [])).toThrow("successful");
  });

  it("hashes object key order consistently and rejects ambiguous values", () => {
    expect(digest({ a: 1, b: 2 })).toBe(digest({ b: 2, a: 1 }));
    expect(() => digest({ a: undefined })).toThrow("finite JSON");
  });
});

describe("execution evidence and isolation", () => {
  it("rejects a same-named tool on a different server", async () => {
    const { engine, callTool } = setup();
    const result = await engine.execute(definition.plan, undefined, undefined, {
      inputs: { x: 2 }, allowedTools: ["other-server/square"],
    });
    expect(result.success).toBe(false);
    expect(callTool).not.toHaveBeenCalled();
  });
  it("binds dependency output and refuses undeclared references", async () => {
    const { engine, callTool } = setup();
    const first = definition.plan.steps[0];
    const plan = { ...definition.plan, steps: [first, {
      ...first, stepId: 2, toolArguments: { x: { $step: "1" } }, dependsOn: [1],
    }], parallelGroups: [[1], [2]] };
    expect((await engine.execute(plan, undefined, undefined, { inputs: { x: 2 } })).finalResult).toBe(16);
    plan.steps[1].dependsOn = [];
    callTool.mockClear();
    expect((await engine.execute(plan, undefined, undefined, { inputs: { x: 2 } })).success).toBe(false);
    expect(callTool).toHaveBeenCalledTimes(1);
  });

  it("does not learn from skipped steps", async () => {
    const learn = vi.fn();
    const engine = new ExecutionEngine(createMockMCP(), createMockMemory({ learn }), AgentCoreConfigSchema.parse({}));
    const result = await engine.execute({
      ...definition.plan, steps: [{ ...definition.plan.steps[0], estimatedConfidence: 0.1 }],
    }, { confidenceThreshold: 0.9 } as any);
    expect(result.success).toBe(false);
    expect(result.stepResults[0].status).toBe("skipped");
    expect(learn).not.toHaveBeenCalled();
  });

  it("supplies tool evidence and isolates concurrent response goals", async () => {
    const seen: string[] = [];
    const llm = { chat: async (messages: any[]) => {
      seen.push(messages[1].content);
      await new Promise((resolve) => setTimeout(resolve, 2));
      return { content: messages[1].content, inputTokens: 0, outputTokens: 0, model: "test", costUsd: 0 };
    } };
    const engine = new ExecutionEngine(createMockMCP(), createMockMemory(), AgentCoreConfigSchema.parse({}), llm);
    const plan = { ...definition.plan, steps: [definition.plan.steps[0], {
      stepId: 2, actionType: "response" as const, description: "Report", dependsOn: [1], estimatedConfidence: 1,
    }], parallelGroups: [[1], [2]] };
    await Promise.all(["first", "second"].map((goal) => engine.execute(plan, undefined, goal, { inputs: { x: 2 } })));
    expect(seen.map((s) => JSON.parse(s).request).sort()).toEqual(["first", "second"]);
    expect(seen.every((s) => JSON.parse(s).evidence[0].toolName === "square")).toBe(true);
  });
});
