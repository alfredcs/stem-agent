import { createHash } from "node:crypto";
import { Ajv } from "ajv";
import type {
  ExecutionPlan, ExecutionResult, ExecutionTrace, AgentMessage, AgentResponse, Principal,
} from "@stem-agent/shared";
import { ExecutionPlanSchema } from "@stem-agent/shared";
import type { ExecutionEngine } from "../execution/execution-engine.js";

/** Deterministic JSON hashing. Undefined and non-JSON values are rejected. */
export function digest(value: unknown): string {
  const canonical = (v: unknown): string => {
    if (v === null || typeof v === "string" || typeof v === "boolean") return JSON.stringify(v);
    if (typeof v === "number" && Number.isFinite(v)) return JSON.stringify(v);
    if (Array.isArray(v)) return `[${v.map(canonical).join(",")}]`;
    if (v && typeof v === "object") return `{${Object.keys(v).sort().map(
      (key) => `${JSON.stringify(key)}:${canonical((v as Record<string, unknown>)[key])}`,
    ).join(",")}}`;
    throw new Error("Validation fingerprints require finite JSON values");
  };
  return createHash("sha256").update(canonical(value)).digest("hex");
}

export interface WorkflowTask {
  id: string;
  kind: string;
  inputs: Record<string, unknown>;
}
export interface WorkflowDefinition {
  id: string;
  kind: string;
  plan: ExecutionPlan;
  inputSchema: Record<string, unknown>;
  /** Non-tool dependencies, e.g. versioned source datasets and evaluator policy. */
  dependencies: string[];
  sourceTaskIds: string[];
}
export interface WorkflowEnvironment {
  /** Trusted host-supplied scope, never read from caller metadata. */
  scope: string;
  /** Include tool:<server>/<name> contract versions, data versions, and policy versions. */
  versions: Readonly<Record<string, string>>;
  allowedTools: readonly string[];
}
export type ValidationPolicy = "selective" | "global" | "always";
export interface ValidationRecord {
  workflowId: string;
  key: string;
  verifierVersion: string;
  scope: string;
  dependencyVersions: Record<string, string>;
  cases: Array<{ taskId: string; executionSuccess: boolean; accepted: boolean }>;
  accepted: boolean;
}
export interface WorkflowRun {
  result: ExecutionResult;
  reused: boolean;
  decision: "reuse" | "validated" | "validation_failed" | "denied" | "unmatched" | "invalid_input" | "missing_dependency";
  validationCases: number;
  record?: ValidationRecord;
}
export interface WorkflowHandler {
  process(taskId: string, message: AgentMessage, principal?: Principal | null): Promise<AgentResponse>;
}

/**
 * Extract a candidate from actual executions of the same explicitly bound plan.
 * This preserves ordering and bindings; it does not infer programs from prose.
 */
export function workflowFromTraces(
  kind: string,
  samples: Array<{ task: WorkflowTask; trace: ExecutionTrace }>,
  inputSchema: Record<string, unknown>,
  dependencies: string[],
): WorkflowDefinition {
  if (samples.length < 3 || new Set(samples.map((s) => s.task.id)).size !== samples.length
    || new Set(samples.map((s) => digest(s.task.inputs))).size !== samples.length) {
    throw new Error("Extraction requires at least three distinct source tasks");
  }
  const plan = ExecutionPlanSchema.parse(samples[0].trace.plan);
  const fingerprint = digest(plan);
  for (const sample of samples) {
    if (sample.task.kind !== kind || !sample.trace.result.success
      || sample.trace.result.stepResults.length !== plan.steps.length
      || sample.trace.result.stepResults.some((r) => {
        const step = plan.steps.find((s) => s.stepId === r.stepId);
        return !step || !r.success || (r.status && r.status !== "succeeded")
          || (step.actionType === "tool_call" && r.toolName !== step.toolName);
      })
      || digest(ExecutionPlanSchema.parse(sample.trace.plan)) !== fingerprint) {
      throw new Error("Extraction requires matching plans and complete successful execution traces");
    }
  }
  const definition = {
    kind, plan, inputSchema: structuredClone(inputSchema),
    dependencies: [...new Set(dependencies)].sort(),
    sourceTaskIds: samples.map((s) => s.task.id).sort(),
  };
  return { ...definition, id: digest(definition).slice(0, 24) };
}

/** Version-keyed replay validation; admission evidence is separate from activations. */
export class ValidatedWorkflowRuntime {
  private readonly cache = new Map<string, ValidationRecord>();
  private readonly pending = new Map<string, Promise<ValidationRecord>>();
  private readonly audit: ValidationRecord[] = [];
  private readonly ajv = new Ajv({ strict: true, allErrors: true });

  constructor(private readonly engine: ExecutionEngine, private readonly policy: ValidationPolicy = "selective") {}

  records(): ValidationRecord[] { return structuredClone(this.audit); }

  private toolKeys(workflow: WorkflowDefinition): string[] {
    return workflow.plan.steps.filter((s) => s.actionType === "tool_call").map((s) => {
      if (!s.serverName || !s.toolName) throw new Error("Validated workflows require server-qualified tools");
      return `${s.serverName}/${s.toolName}`;
    });
  }

  async run(
    workflow: WorkflowDefinition,
    task: WorkflowTask,
    environment: WorkflowEnvironment,
    validationTasks: readonly WorkflowTask[],
    verifier: { version: string; evaluate: (task: WorkflowTask, result: ExecutionResult) => boolean | Promise<boolean> },
  ): Promise<WorkflowRun> {
    const fail = (decision: WorkflowRun["decision"], error: string): WorkflowRun => ({
      decision, reused: false, validationCases: 0,
      result: { success: false, stepResults: [], finalResult: { error } },
    });
    if (workflow.kind !== task.kind) return fail("unmatched", "Workflow trigger does not match task");
    const checkInput = this.ajv.compile(workflow.inputSchema);
    if (!checkInput(task.inputs)) return fail("invalid_input", this.ajv.errorsText(checkInput.errors));
    const tools = [...new Set(this.toolKeys(workflow))].sort();
    if (tools.some((tool) => !environment.allowedTools.includes(tool))) {
      return fail("denied", "Required tool capability is absent");
    }
    const keys = [...new Set([...workflow.dependencies, ...tools.map((tool) => `tool:${tool}`)])].sort();
    if (keys.some((key) => !Object.hasOwn(environment.versions, key))) {
      return fail("missing_dependency", "A declared dependency has no version");
    }
    const relevant = Object.fromEntries(keys.map((key) => [key, environment.versions[key]]));
    const versions = this.policy === "global" ? { ...environment.versions } : relevant;
    const key = digest({
      workflow, scope: environment.scope, versions, verifier: verifier.version,
      // Changing the validation set invalidates the record, even with the same verifier.
      validationTasks,
    });
    let record = this.policy === "always" ? undefined : this.cache.get(key);
    const reused = !!record?.accepted;
    let validationCases = 0;
    if (!record) {
      // A denied request never reaches replay. Concurrent equivalent admissions share work.
      let replay = this.pending.get(key);
      if (!replay) {
        if (validationTasks.length < 3
          || new Set(validationTasks.map((t) => t.id)).size !== validationTasks.length
          || new Set(validationTasks.map((t) => digest(t.inputs))).size !== validationTasks.length
          || validationTasks.some((t) => t.kind !== workflow.kind || t.id === task.id
            || workflow.sourceTaskIds.includes(t.id) || !checkInput(t.inputs))) {
          throw new Error("Validation requires three distinct, valid, non-training tasks excluding the current task");
        }
        validationCases = validationTasks.length;
        replay = (async (): Promise<ValidationRecord> => {
          const cases: ValidationRecord["cases"] = [];
          for (const test of validationTasks) {
            const result = await this.engine.execute(workflow.plan, undefined, undefined, {
              inputs: test.inputs, allowedTools: environment.allowedTools, learn: false,
            });
            let accepted = false;
            try { accepted = result.success && await verifier.evaluate(test, result); } catch { /* fail closed */ }
            cases.push({ taskId: test.id, executionSuccess: result.success, accepted });
          }
          const report: ValidationRecord = {
            workflowId: workflow.id, key, verifierVersion: verifier.version,
            scope: environment.scope, dependencyVersions: relevant, cases,
            accepted: cases.every((test) => test.accepted),
          };
          this.audit.push(report);
          // A failed replay is not cached: transient faults must remain recoverable.
          if (report.accepted) this.cache.set(key, report);
          return report;
        })();
        this.pending.set(key, replay);
      }
      try { record = await replay; } finally {
        if (this.pending.get(key) === replay) this.pending.delete(key);
      }
    }
    if (!record.accepted) return { ...fail("validation_failed", "Workflow failed replay validation"), record, validationCases };
    const result = await this.engine.execute(workflow.plan, undefined, undefined, {
      inputs: task.inputs, allowedTools: environment.allowedTools, learn: false,
    });
    // A runtime failure revokes this record; successful execution is not added as validation evidence.
    if (!result.success) this.cache.delete(key);
    return { result, reused, decision: reused ? "reuse" : "validated", validationCases, record };
  }
}
