# Roomer coding guidelines

Apply these guidelines to all future work in this project:

- Use simple, straightforward Django code and descriptive names.
- Prefer Django's built-in features and normal project structure.
- Avoid unnecessary abstractions, clever shortcuts, deeply nested logic, and extra dependencies.
- Keep separate files when they make responsibilities clearer; fewer files does not automatically mean simpler code.
- Add short comments explaining important logic and why it is needed, especially permissions, verification, file access, and transactions.
- Do not comment every obvious line.
- Preserve necessary security and validation.
- Implement requested tasks directly, keeping scope small and avoiding extra features.
- State the page or feature's purpose in 1–2 sentences before starting work.
- Keep final reports short: what changed, check results, and what to verify manually. Explain changed files, request flow, and important functions briefly when needed; do not give tutorials or repeat code in chat.
- Ask only when essential information is missing.
- Do not commit or push unless requested. After completing a task, wait for the next instruction.

## Checks and testing

- Use manual/browser checks by default for all Roomer tasks.
- Do not write or run automated tests unless absolutely necessary, including for behaviour, authentication, permissions, models, or migrations.
- If an automated check is essential, briefly explain why before running only the smallest relevant check.
- Do not automatically run suites after tasks or milestones, including before merging or pushing.
- Do not repeat passed checks.
- Keep reports short and accurately state what was checked; do not imply automated verification when only manual checks were performed.
- Documentation-only changes do not need tests.

## Codebase exploration with Graphify

A local Graphify knowledge graph lives in `graphify-out/` (gitignored). It is built from the code with local tree-sitter AST parsing only; no LLM backend or cloud service is configured.

- Use Graphify as the first point of reference for codebase exploration when relevant (when `graphify-out/graph.json` exists).
- Identify affected modules and dependencies before reading source files.
- Read only the source files necessary for the current task.
- Avoid repeatedly scanning the entire repository.
- Treat the actual source code as the source of truth; the graph is a navigation aid and may be stale.
- Keep graph updates incremental whenever supported (`graphify update .`), not a full rebuild.
- Do not rebuild the entire graph for minor changes.
- Avoid unnecessary tool calls, lengthy explanations and repeated verification.
- Do not run the full test suite unless explicitly requested.
- Run targeted tests only when necessary to verify important changes.
- Preserve existing functionality and coding conventions.
- Do not commit `graphify-out/` or any generated graph artifact; keep it local.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify` (or `$graphify` in Codex), use the installed graphify skill or instructions before doing anything else.

Rules:
- When graphify-out/graph.json exists, use the graph before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. For a precise structural lookup, run a terse `file:line` command — `graphify def NAME`, `graphify callers NAME` / `graphify callees NAME` (add `--depth 3` for callers of callers), `graphify chain FROM TO`, `graphify importers FILE`, `graphify tests NAME`, or `graphify outline FILE`; `callers` already cross-checks with rg, so do not grep again to confirm. Use `graphify query "<question>"` for a broad question about how a feature spans files. Read raw files only for the lines these commands point to. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- `graphify-out/` is gitignored in this project: keep the graph and its generated artifacts local, and never commit or push them.
