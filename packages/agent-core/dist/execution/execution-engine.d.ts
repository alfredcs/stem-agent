import type { IMCPManager, IMemoryManager, ExecutionPlan, ExecutionResult, StepResult, BehaviorParameters, ExecutionContext } from "@stem-agent/shared";
import type { AgentCoreConfig } from "../config.js";
import type { ILLMClient } from "../llm/index.js";
/** Resolve explicit references without interpolation, eval, or prototype traversal. */
export declare function bindArguments(value: unknown, inputs: Record<string, unknown>, results: ReadonlyMap<number, StepResult>, dependencies: readonly number[]): unknown;
/**
 * Executes dependency groups with request-local state. A task-specific evaluator
 * is still needed to establish correctness beyond successful tool execution.
 */
export declare class ExecutionEngine {
    private readonly mcp;
    private readonly memory;
    private readonly config;
    private readonly llmClient?;
    private readonly log;
    constructor(mcp: IMCPManager, memory: IMemoryManager, config: AgentCoreConfig, llmClient?: ILLMClient | undefined);
    execute(plan: ExecutionPlan, behavior?: BehaviorParameters, userQuery?: string, context?: ExecutionContext): Promise<ExecutionResult>;
    private validateSchedule;
    private executeStep;
    private withTimeout;
}
//# sourceMappingURL=execution-engine.d.ts.map