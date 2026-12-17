---
globs: domains/finance/**
---

# Finance domain

Retain the finance persona's separation of sourced facts and projections.
Represent monetary values with explicit currency and decimal precision;
avoid treating binary floating-point output as a settlement guarantee.

The persona names bloomberg-mcp, risk-engine, and compliance-checker.
These are required-service identifiers, not evidence of configured or
validated connections. Compliance checks should identify the governing
rule and its source, not imply regulatory certification.

Testing should cover currency mismatches, absent data, dated market quotes,
and rejected tool calls. Do not put account data or credentials in fixtures.
