---
name: differentiate-agent
description: Configure a STEM Agent domain persona, starter skills, and local MCP host entry when specializing this repository for a named domain.
---

# Differentiate a STEM Agent

Use `$ARGUMENTS` as the requested domain and requirements. Keep changes within
that domain and its supporting configuration.

Read `shared/src/types/domain-persona.ts` for the current `DomainPersona`
schema, `src/persona-loader.ts` for loading behavior, and a neighboring domain
for the registration pattern. Create `domains/<name>/persona.json` with a
matching domain tag so the loader can find its compiled skills.

Choose a supported strategy: `react` for tool-oriented workflows, `reflexion`
for iterative checking, `chain_of_thought` for sequential reasoning, or
`internal_debate` when alternative interpretations are useful. Use the enum
accepted by the schema, not an abbreviation.

Create `domains/<name>/skills.ts` exporting
`registerDomainSkills(manager: SkillManager)`. Register reviewed starter
skills with `manager.registerPlugin(...)`; specify actual trigger conditions,
procedure steps or tool arguments, and initial maturity. Do not assume a
persona's tool allowlist independently authorizes a stored skill's execution.

Add `.claude/rules/<name>-domain.md`, scoped to `domains/<name>/**`, with
domain-specific data conventions and testing guidance. Keep development rules
separate from runtime checks.

If requested for local MCP use, add an entry to `.mcp.json` using
`node dist/mcp-entrypoint.js` and the relative `DOMAIN_PERSONA` path.
`StemMCPServer` exposes the running agent through that entrypoint.
Document any required external MCP servers; server names in a persona do not
provision connections. Keep credentials in the user's existing environment
or `.env`, never in persona files or the example `mcp.json` configuration.

Verification:

- Validate the persona with `DomainPersonaSchema`.
- Build with `npm run build` and confirm the domain module is emitted.
- Run relevant persona, skill, and entrypoint tests.
- Check that domain tags, compiled module paths, and local MCP configuration
  agree. A passing structure test does not establish domain-task accuracy.
