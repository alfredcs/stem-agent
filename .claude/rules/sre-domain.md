---
globs: domains/sre/**
---

# SRE domain

Keep read-only diagnosis distinguishable from remediation. A safe_restart
procedure must carry its target service and blast radius; a procedure name
alone is not authorization to execute it.

Use documented runbooks and preserve the persona's escalation conditions.
The datadog-mcp, pagerduty-mcp, and kubernetes-mcp identifiers describe
external dependencies; they do not provision access. Use consistent service
identifiers, UTC timestamps, and explicit metric units.

Testing should include unavailable telemetry, stale alerts, tool timeouts,
and a remediation request exceeding the permitted service scope.
