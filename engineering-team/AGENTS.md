# Codex rules — AgentForge

- Preserve the repository's existing lessons and tests.
- Inspect before editing. One concept per change; small diffs.
- Implement working code rather than speculative abstractions.
- Never claim an LLM or MCP call occurred when using a demo trace.
- Do not introduce arbitrary shell execution on the API host.
- Enforce tool permissions in code, not just prompts.
- Never commit secrets or edit tests to make an implementation pass.
- Run relevant tests and report exact outcomes, failures and limitations.
- Keep output concise: changed files, tests, blockers.
