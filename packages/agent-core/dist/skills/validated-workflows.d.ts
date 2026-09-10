import type { ExecutionPlan, ExecutionResult, ExecutionTrace, AgentMessage, AgentResponse, Principal } from "@stem-agent/shared";
import type { ExecutionEngine } from "../execution/execution-engine.js";
/** Deterministic JSON hashing. Undefined and non-JSON values are rejected. */
export declare function digest(value: unknown): string;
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
    cases: Array<{
        taskId: string;
        executionSuccess: boolean;
        accepted: boolean;
    }>;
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
export declare function workflowFromTraces(kind: string, samples: Array<{
    task: WorkflowTask;
    trace: ExecutionTrace;
}>, inputSchema: Record<string, unknown>, dependencies: string[]): WorkflowDefinition;
/** Version-keyed replay validation; admission evidence is separate from activations. */
export declare class ValidatedWorkflowRuntime {
    private readonly engine;
    private readonly policy;
    private readonly cache;
    private readonly pending;
    private readonly audit;
    private readonly ajv;
    constructor(engine: ExecutionEngine, policy?: ValidationPolicy);
    records(): ValidationRecord[];
    private toolKeys;
    run(workflow: WorkflowDefinition, task: WorkflowTask, environment: WorkflowEnvironment, validationTasks: readonly WorkflowTask[], verifier: {
        version: string;
        evaluate: (task: WorkflowTask, result: ExecutionResult) => boolean | Promise<boolean>;
    }): Promise<WorkflowRun>;
}
//# sourceMappingURL=validated-workflows.d.ts.map