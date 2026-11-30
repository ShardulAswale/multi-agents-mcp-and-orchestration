# ADR 0001 — Event-first foundation

**Decision:** implement typed persisted events and a read-only UML replay viewer before live MCP execution.

**Why:** the user can inspect causality, tool-call evidence, and replay semantics while the system is still small.

**Rejected:** adding nine agent stubs, speculative production integrations, and fake successful MCP calls.

**Trade-off:** the first release is a working replay scaffold, not an autonomous agent.
