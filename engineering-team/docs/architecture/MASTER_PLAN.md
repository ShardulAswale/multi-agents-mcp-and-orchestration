# AgentForge master plan — implementation baseline

Source of truth: the user-reviewed **Master Plan v2**, 30 November 2026.

## Principles

- Learning-first, showcase-ready engineering team with MCP.
- Build real event recording and UML replay before multi-agent complexity.
- All mock/demo runs must be visibly labelled; only real verified execution earns success claims.
- Single-agent baseline precedes Planner, Developer, Tester and Reviewer.
- Tests are protected from edits by the Developer; held-out checks verify real changes.
- Local-first execution, public read-only replay showcase; **no public code execution**.
- Small changes, explicit permissions, objective evaluation.
- Tool functionality is headless and independent from MCP adapters, event storage and React.
- Event recording observes execution on a best-effort basis; recorder or visualiser failure never changes a tool result.
- One structured result may feed agents, raw JSON, replay and specialised visualisers without re-execution.

## Phases

0. Ground rules: repo scaffold, instructions, tests and CI.
1. Events and replay: typed events, persistent store, sequence viewer, real filesystem MCP call.
2. MCP foundation: client/server, permissions, sandboxed terminal, real single-agent loop.
3. Evaluation: seeded bugs and repeatable single-agent baseline.
4. Multi-agent team: planner/developer/tester/reviewer with typed handoffs and waterfall.
5. Approvals and GitHub: gated PR creation, idempotent writes.
6. Protocol depth: A2A, MCP long-running tasks and Playwright.
7. Showcase: public *read-only* replay, measured report and architecture graph.

## Status

Phase 0 and Phase 1 are implemented: the API records synthetic demos, a real restricted filesystem MCP read, or a real allowlisted product-page MCP check. The headless-tool foundation now provides typed filesystem and browser tools plus a raw Tool Playground, while UML replay is an optional module. The web check is deterministic retrieval, not an LLM agent. LLM execution, sandboxing, and CI verification remain separate work.

## Event schema decisions

Per-run monotonic sequence numbers, run and span IDs, parent span, event status, redacted summaries and origin (`actual` or `demo`). Frontend replay reads stored events only. No tool execution occurs during replay.

## Security gate

Before enabling external code: isolated ephemeral sandbox, non-root worker, protected tests, no host shell/network escape, authenticated API, tool allowlists, cost/step budgets, approval gates, and an audit trail.
