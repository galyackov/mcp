# Progress

## Goals
- [ ] 1. Agent loop: the model picks a tool, code runs it, the model sees the result
- [ ] 2. Read agent runs and sort the failures into types
- [ ] 3. Turn failure types into evals (code checks first, LLM judge only where code cannot check)
- [ ] 4. Run each case several times and explain why one run is not enough
- [ ] 5. Check the LLM judge against my own labels
- [ ] 6. Block a bad prompt change before deployment by comparing with a baseline
- [ ] 7. Monitor production without expected answers; tell "agent changed" from "users changed"

## Log
- 2026-12-17: Project set up (CLAUDE.md, PROGRESS.md). Starting goal 1.
- 2026-12-20: Decisions: model `claude-haiku-5-5`; official SDK `@anthropic-ai/sdk`
  (tutor also shows what the SDK does under the hood: headers, retries, types).
  API key lives in env var `ANTHROPIC_API_KEY` on the cloud environment `mcp`
  (needs a new session in that environment). Local learning: `.env` + `.gitignore` + `.env.example`.
  Next: goal 1, step 0 — one model call, no tools.
