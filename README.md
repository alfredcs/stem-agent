# STEM Agent

**Self-adapting, Tool-enabled, Extensible, Multi-agent System**

A modular AI agent architecture inspired by biological pluripotency. Like a stem cell that differentiates into specialized cell types, the STEM Agent starts as an undifferentiated core and specializes through environmental signals: MCP tool servers provide domain capabilities, caller interactions shape behavioral adaptation, and recurring patterns crystallize into reusable skills.

## Key Features

- **Protocol adapters**: A2A, AG-UI, A2UI, UCP, and AP2 handlers in one Express.js gateway, plus four framework adapters (AutoGen, CrewAI, LangGraph, OpenAI Agents SDK). Compatibility varies by adapter; the A2A handler uses legacy task methods.
- **Shared execution core**: Perceive, Adapt, Skill Match, Reason, Plan, Execute, and Respond, with background profile and utility updates. Both paths record execution episodes; background updates are not durable.
- **Reusable skills**: Relevant configured skills can bypass reasoning and planning. The environmental workflow path extracts explicitly bound plans from execution traces and admits them through independent replay validation; legacy text crystallization remains separate.
- **Caller adaptation**: A 21-field profile schema whose updater supports ten numeric EMA fields; the intended perception path supplies three style signals. Six behavior settings derive from caller/task signals; other settings retain defaults or persona overrides.
- **Four memory interfaces**: Episodic history, semantic triples, procedures, and user context, with utility-based ranking and an optional promote/merge/prune consolidator. Default entrypoints use in-memory stores and do not enable that consolidator.
- **MCP-native tool integration**: All domain capabilities acquired at runtime via Model Context Protocol; agent reasoning stays domain-agnostic
- **Commerce prototypes**: Local adapters inspired by the external UCP and AP2 projects, covering checkout and mandate state. AP2 does not invoke the agent core or settle payments.
- **Pluggable security**: JWT, OAuth2, SAML, API Key authentication with TTL-based policy caching and rate limiting

## Architecture

![Evaluated environmental workflow path](./docs/paper/architecture.svg)

The diagram shows the evaluated environmental workflow path. The wider architecture is organized into five layers, each a distinct concern. The Agent Core (Layer 3) is the undifferentiated core that differentiates through protocol handlers (Layer 2) and tool bindings (Layer 5) into specialized capabilities, while Memory (Layer 4) provides persistent state that guides future adaptation.

For multi-agent orchestration, see [stem-platform](../../stem-platform), which composes multiple STEM Agent instances into complex workflows through delegation, consensus, pipeline, and swarm collaboration patterns.

## Paper

The revised [manuscript](./docs/paper/stem_agent.pdf) studies dependency-scoped
validation of environmental workflows. Its reproducible evaluation uses public EPA
observations, 144 held-out tasks, seven policies, eight conditions, and three HTTP
paths (24,192 requests). The revised suite passes 592 tests in 50 files.

Selective validation reduces replay work under declared changes, but cached
records miss undeclared payload corruption. The paper reports that limitation and
the cost of repeated failed admission. No model-performance claim is made.
See [publication materials](./docs/paper/README.md) and the
[experiment protocol and reproduction guide](./experiments/environmental/README.md).

```bash
npm ci --ignore-scripts --no-audit --no-fund
npm run build
LOG_LEVEL=silent node experiments/environmental/run.mjs
python3 experiments/environmental/analyze.py --figures
```

## Quickstart

```bash
# 1. Clone and install
git clone <repo-url> && cd stem-agent
npm install

# 2. Start infrastructure
docker compose up -d postgres redis

# 3. Set environment (copy env.example to .env and edit)
cp env.example .env
# At minimum, set AWS_REGION for Bedrock or ANTHROPIC_API_KEY for direct API

# 4. Build
npm run build

# 5. Run the agent
node packages/standard-interface/dist/index.js

# 6. Test with CLI
node packages/caller-layer/dist/human/cli.js

# 7. Or run the full demo
./scripts/demo.sh
```

## Packages

| Package | Layer | Description |
|---------|-------|-------------|
| `shared` | -- | Shared types, errors, logger |
| `packages/mcp-integration` | 5 | MCP server management, tool discovery |
| `packages/memory-system` | 4 | Episodic, semantic, procedural memory + ATLAS self-learning |
| `packages/agent-core` | 3 | Perception, reasoning, planning, execution |
| `packages/standard-interface` | 2 | REST, WebSocket, A2A, AG-UI, A2UI, UCP, AP2 gateway |
| `packages/caller-layer` | 1 | CLI, web dashboard, SDKs |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/.well-known/agent.json` | A2A Agent Card discovery |
| POST | `/a2a` | A2A JSON-RPC 2.0 endpoint |
| POST | `/api/v1/chat` | Send a chat message |
| POST | `/api/v1/chat/stream` | Streaming chat (SSE) |
| WS | `/ws` | WebSocket real-time chat |
| GET | `/api/v1/agent/profile/:id` | Caller profile |
| GET | `/api/v1/agent/behavior` | Current behavior parameters |
| GET | `/api/v1/mcp/tools` | List available MCP tools |
| POST | `/ag-ui` | AG-UI SSE streaming (typed events) |
| POST | `/a2ui/render` | A2UI dynamic surface rendering (SSE) |
| POST | `/a2ui/action` | A2UI client action handler |
| GET | `/.well-known/ucp` | UCP discovery profile |
| POST | `/ucp/checkout-sessions` | UCP create checkout session |
| GET | `/ucp/checkout-sessions/:id` | UCP get checkout session |
| POST | `/ucp/checkout-sessions/:id/complete` | UCP complete checkout |
| POST | `/ap2/mandates/intent` | AP2 create intent mandate |
| POST | `/ap2/mandates/payment` | AP2 create payment mandate |
| POST | `/ap2/mandates/payment/:id/approve` | AP2 approve payment |
| POST | `/ap2/mandates/payment/:id/reject` | AP2 reject payment |
| GET | `/ap2/receipts/:id` | AP2 get payment receipt |
| GET | `/ap2/audit/:intentId` | AP2 audit trail |

## Configuration

Configuration is loaded from `config.yaml` at the project root. Key sections:

- **agent** — Agent identity (id, name, version)
- **llm** — Model provider and tiering (perception, reasoning, planning, formatting, evaluation)
- **embedding** — Embedding provider and model
- **mcp_servers** — MCP server definitions (transport, command, args)
- **persistence** — PostgreSQL connection
- **memory** — Working memory capacity, consolidation interval
- **cost** — Budget limits (per-interaction, per-user daily, monthly)
- **server** — Host, port, concurrency

See `stem-agent-design.md` Section 12 for the full reference.

## Docker Compose Profiles

```bash
# Infrastructure only (postgres + redis)
docker compose up -d

# Dev mode (adds pgAdmin)
docker compose --profile dev up -d

# Production (includes stem-agent service)
docker compose --profile prod up -d
```

## Enterprise operations

Hardening controls ship opt-in so the quickstart stays simple. Enable as
your deployment matures:

| Concern | Control | Enable |
|---------|---------|--------|
| Production deploy | [Dockerfile](./Dockerfile), [deploy/k8s/](./deploy/k8s/), [docs/deployment.md](./docs/deployment.md) | container image + manifests |
| Security headers | `securityHeadersMiddleware` | `SECURITY_HELMET=true` |
| Audit log | `auditLogMiddleware` (SIEM-ready JSON events) | `AUDIT_LOG_ENABLED=true` |
| RBAC | `requirePermission(perm)` middleware | per-route wiring |
| PII redaction | pino `redact` defaults | on by default; `LOG_REDACT=off` to disable |
| Metrics | `/metrics` Prometheus exposition | `METRICS_ENABLED=true` |

Full guides: [security](./docs/security.md) · [observability](./docs/observability.md) · [deployment](./docs/deployment.md).

Industry-aligned personas live under [`domains/`](./domains/) — `sre`,
`finance`, `ai-research`, `healthcare`, and `legal` each ship persona config
and starter skills.

Try the enterprise-ops smoke test:

```bash
STEM_API_KEY=... python examples/08_enterprise_operations.py
```

## Development

```bash
npm run build        # Build all packages
npm run test         # Run all tests
npm run typecheck    # Type-check all packages
npm run clean        # Remove dist directories
```

## License

A software license is awaiting the authors' selection; no open-source grant is currently asserted. See [author declarations](./docs/paper/author_declarations.md). Third-party dependencies retain their own licenses.
