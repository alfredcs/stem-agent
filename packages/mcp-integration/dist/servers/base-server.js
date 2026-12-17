import { createLogger, BaseError, } from "@stem-agent/shared";
import { MCPToolExecutionError, MCPToolNotFoundError } from "../errors.js";
import { Ajv } from "ajv";
import { Ajv2020 } from "ajv/dist/2020.js";
/**
 * Abstract base class for all MCP servers in this layer.
 *
 * Subclasses implement {@link initialize} to register their tools via
 * {@link registerTool}. The manager calls {@link start}, {@link stop},
 * {@link listTools}, and {@link executeTool}.
 */
export class BaseMCPServer {
    config;
    logger;
    tools = new Map();
    running = false;
    ajv = new Ajv({ strict: false, allErrors: true });
    ajv2020 = new Ajv2020({ strict: false, allErrors: true });
    compileSchema(schema) {
        return typeof schema.$schema === "string" && schema.$schema.includes("2020-12")
            ? this.ajv2020.compile(schema) : this.ajv.compile(schema);
    }
    constructor(config, logger) {
        this.config = config;
        this.logger = logger ?? createLogger(`mcp-server:${config.name}`);
    }
    /** The unique name of this server (from config). */
    get name() {
        return this.config.name;
    }
    /** Whether this server has been started. */
    get isRunning() {
        return this.running;
    }
    /**
     * Start the server: run subclass initialization, then mark as running.
     * Subclasses should NOT override this — override {@link initialize} instead.
     */
    async start() {
        if (this.running)
            return;
        this.logger.info({ server: this.name }, "starting MCP server");
        await this.initialize();
        this.running = true;
    }
    /** Stop the server and clean up resources. */
    async stop() {
        if (!this.running)
            return;
        this.running = false;
        await this.cleanup();
        this.logger.info({ server: this.name }, "stopped MCP server");
    }
    /** Health check — returns true if the server is running. Override for deeper checks. */
    async healthCheck() {
        return this.running;
    }
    /** Return all resources provided by this server. Override in subclasses that support resources. */
    listResources() {
        return [];
    }
    /** Read a resource by URI. Override in subclasses that support resources. */
    async readResource(_uri) {
        throw new BaseError("Resources not supported by this server", {
            code: "NOT_SUPPORTED",
            statusCode: 501,
        });
    }
    /** Return all tools registered by this server. */
    listTools() {
        return [...this.tools.values()].map((t) => ({
            name: t.name,
            description: t.description,
            parameters: t.parameters,
            serverName: this.name,
            ...(t.inputSchema ? { inputSchema: t.inputSchema } : {}),
            ...(t.outputSchema ? { outputSchema: t.outputSchema } : {}),
        }));
    }
    /**
     * Execute a tool by name.
     * @returns An {@link MCPToolResult} with success/failure and timing.
     */
    async executeTool(toolName, args) {
        const entry = this.tools.get(toolName);
        if (!entry) {
            throw new MCPToolNotFoundError(toolName, this.name);
        }
        const start = performance.now();
        try {
            if (entry.validateInput && !entry.validateInput(args)) {
                throw new Error(`Invalid tool arguments: ${this.ajv.errorsText(entry.validateInput.errors)}`);
            }
            const data = await entry.handler(args);
            if (entry.validateOutput && !entry.validateOutput(data)) {
                throw new Error(`Invalid tool output: ${this.ajv.errorsText(entry.validateOutput.errors)}`);
            }
            return {
                toolName,
                success: true,
                data,
                durationMs: Math.round(performance.now() - start),
            };
        }
        catch (err) {
            const message = err instanceof Error ? err.message : String(err);
            return {
                toolName,
                success: false,
                data: null,
                error: message,
                durationMs: Math.round(performance.now() - start),
            };
        }
    }
    /* ------------------------------------------------------------------ */
    /*  Protected helpers for subclasses                                   */
    /* ------------------------------------------------------------------ */
    /**
     * Register a tool that this server provides.
     * Called during {@link initialize}.
     */
    registerTool(name, description, parameters, handler, schemas) {
        if (this.tools.has(name)) {
            throw new MCPToolExecutionError(name, `Tool "${name}" already registered on "${this.name}"`);
        }
        this.tools.set(name, {
            name, description, parameters, handler, ...schemas,
            validateInput: schemas?.inputSchema ? this.compileSchema(schemas.inputSchema) : undefined,
            validateOutput: schemas?.outputSchema ? this.compileSchema(schemas.outputSchema) : undefined,
        });
        this.logger.debug({ tool: name }, "registered tool");
    }
    /** Optional cleanup hook called by {@link stop}. Override as needed. */
    async cleanup() {
        /* no-op by default */
    }
}
//# sourceMappingURL=base-server.js.map