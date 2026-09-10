import { it, expect } from "vitest";
import { createServer } from "node:http";
import { randomUUID } from "node:crypto";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/streamableHttp.js";
import { z } from "zod";
import { RemoteMCPServer } from "../../servers/remote-mcp-server.js";
import { BaseMCPServer } from "../../servers/base-server.js";

it("validates declared JSON Schema 2020-12 contracts", async () => {
  class Server extends BaseMCPServer {
    protected async initialize() {
      this.registerTool("tuple", "A structured measurement", [], async (args) => args, {
        inputSchema: {
          $schema: "https://json-schema.org/draft/2020-12/schema",
          type: "object", required: ["value"], properties: {
            value: { type: "array", prefixItems: [{ type: "number" }, { const: "ug/m3" }], items: false, minItems: 2 },
          },
        },
      });
    }
  }
  const server = new Server({ name: "schema", transport: "stdio", args: [], env: {}, capabilities: [], autoConnect: true });
  await server.start();
  expect((await server.executeTool("tuple", { value: [2, "ug/m3"] })).success).toBe(true);
  expect((await server.executeTool("tuple", { value: [2, "wrong-unit"] })).success).toBe(false);
  await server.stop();
});

it("uses the official Streamable HTTP SDK and preserves schemas, structured output, and tool errors", async () => {
  const sdk = new McpServer({ name: "fixture", version: "1" });
  sdk.registerTool("observation", {
    inputSchema: { query: z.object({ fail: z.boolean() }) },
    outputSchema: { value: z.number() },
  }, async ({ query }) => query.fail
    ? { isError: true, content: [{ type: "text" as const, text: "Observation unavailable" }] }
    : { content: [{ type: "text" as const, text: "7.5" }], structuredContent: { value: 7.5 } });
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: () => randomUUID() });
  await sdk.connect(transport);
  const http = createServer((req, res) => { void transport.handleRequest(req, res); });
  await new Promise<void>((resolve, reject) => {
    http.once("error", reject);
    http.listen(0, "127.0.0.1", resolve);
  });
  const port = (http.address() as { port: number }).port;
  const remote = new RemoteMCPServer({
    name: "fixture", transport: "streamable-http", url: `http://127.0.0.1:${port}/mcp`,
    args: [], env: {}, capabilities: [], autoConnect: true,
  });
  try {
    await remote.start();
    expect(remote.listTools()[0].inputSchema).toHaveProperty("properties.query");
    expect((await remote.executeTool("observation", { query: { fail: false } })).data).toEqual({ value: 7.5 });
    expect((await remote.executeTool("observation", { query: { fail: true } })).success).toBe(false);
    expect((await remote.executeTool("observation", { query: { fail: "bad" } })).error).toContain("Invalid tool arguments");
  } finally {
    await remote.stop();
    await sdk.close();
    http.closeAllConnections();
    await new Promise<void>((resolve) => http.close(() => resolve()));
  }
});
