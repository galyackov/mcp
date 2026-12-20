# Progress

## Goals
- [x] 1. Agent loop: the model picks a tool, code runs it, the model sees the result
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
- 2026-12-20: User cloned the repo locally and pushed `.gitignore` (`.env`) and `.env.example`
  (empty value). Lesson learned the hard way: a key was pasted into a file name, GitHub push
  protection blocked the push; the key was exposed in chat and must be revoked.
  Next: goal 1, step 0 — `package.json`, install SDK, one model call.
- 2026-12-20: `package.json` (`"type": "module"`), SDK `@anthropic-ai/sdk@1.23.0` installed,
  `node_modules` ignored. Fixed invalid JSON (missing comma, duplicate `type`).
  Next: get `node -v`, decide how to run TypeScript, write first model call.
- 2026-12-20: Step 0 done: `src/first-call.ts` makes one call to `claude-haiku-5-5`.
  Read the first run: (1) answer truncated (`stop_reason: "max_tokens"`) — first code check;
  (2) free text instead of a spec — no `system` prompt, no structure.
  Tutor cleaned up the file at user's request (warn + non-zero exit code on truncation).
  Interview Q "how do you know a fluent answer is wrong without a human?" — user answered "LLM judge";
  critique: skipped code checks, and who checks the judge? (goals 3 and 5).
  Next: goal 1, step 1 — give the model a tool and run the agent loop.
- 2026-12-20: Design decision (user): several small tools (`add_table`, `add_page`, `add_payment`)
  instead of one `submit_spec` — reason: to learn a real loop. Accepted costs: more model calls,
  need a max-turns cap and an explicit end condition.
- 2026-12-20: Product change (user decision): the app-spec agent felt too abstract to judge.
  New agent under test: **expense classifier** — free-text expenses ("coffee 18, Rav-Kav 50,
  Netflix 55") → tools put each expense in a category from a fixed list and compute totals.
  `src/agent.ts` (spec tools) is now obsolete. CLAUDE.md "What we build" needs updating.
  Next: design categories, tools and the loop for the new agent.
- 2026-12-20: Decided: real transactions from Isracard and Cal exports. Value = know where the
  money goes, find subscriptions and double charges. Measure = user labels ~100 transactions
  (gold set). Private data stays out of git (`data/` in `.gitignore`). Two sources → normalize
  both into one common format in code before the model sees anything.
- 2026-12-20: Exports are PDF only. `pdftotext -layout` gives readable Hebrew. Found: invisible
  bidi marks (U+202A/B/C) around text; merchant/branch/details mixed by RTL order; foreign-currency
  rows have continuation lines; statement total line "סה"כ לתאריך ₪ 7,915.60" (Cal, 15/10/26).
  User decisions: code extracts date + charged amount + transaction amount/currency, rest of the
  line is `description`; drop continuation lines; totals use charged amount (installments!);
  Bit transfers to people = category "transfers"; issuer branch (ענף) NOT shown to the model
  (avoid copying) — but it leaks into `description`, and it can serve as a baseline.
  Reconciliation check: sum of charged amounts must equal the statement total.
- 2026-12-20: `src/parse.ts` (tutor wrote it at user's request): Cal statement text → 25 transactions,
  total 7,915.60 = statement total (OK). Reconciliation caught a real bug first: a row split over
  3 lines by the bank's side banner (39.98 missing). Fix: join split rows; warn instead of silently
  skipping. Isracard format not handled yet.
  Interview Q "agent failure or bad input?" — user: "parsing is deterministic so I trust it".
  Critique: deterministic ≠ correct (the parser missed 39.98 every time); trust comes from the
  independent check. Good idea from user: repeated runs + flag source errors (double charges).
  Next: categories list + tools for the classifier, then the agent loop (goal 1).
- 2026-12-20: Classifier design (user decisions):
  categories: groceries, restaurants, housing, communication, subscriptions, travel, transport,
  shopping, health, transfers, other. Category by merchant type, not place (restaurant in Italy =
  restaurants). `other` only when nothing fits; after 4-5 runs review what lands in `other` for
  a missing category (model may propose, user decides; a category change = a versioned change).
  Transactions go in the first message (small, always needed). Tool `classify_transaction`
  (id, category, merchant, needs_review, reason), one call per transaction, parallel calls allowed.
  Code rejects unknown category / unknown id / duplicate id; after the loop, check all ids classified.
- 2026-12-20: Goal 1 done. First real run of `src/classify.ts` on Cal Oct-2026: end_turn after 3 turns,
  25/25 classified, 1 rejected tool call (model recovered), needs_review 9/25, other 1.
  Next (goal 2): user reads the run, marks wrong categories, and we sort failures into types.
- 2026-12-20: Goal 2 started — user read run 1: of 9 needs_review only 2 were wrong (over-cautious flag);
  the `other` one should be shopping (genuinely ambiguous); merchant extraction OK.
  Open: how many UNflagged transactions were wrong? Rejected calls are now printed.
  Interview Q "25/25 classified — does it work?": user separated "ran to completion" from
  "classified well". Critique: right split; missing *how* to know (gold labels → accuracy, several runs).
- 2026-12-20: Gold set setup (user decision: prefilled template + 10 blind rows to measure anchoring).
  `parse.ts` adds a stable `key` (date|amount|description#n). `classify.ts` saves every run to
  `data/runs/<time>.json` (input, system prompt, turns, usage, rejected calls, results).
  `src/make-gold.ts` builds `data/gold.csv` from a run (never overwrites existing labels).
  Next: user runs classify once, builds gold.csv, labels it in Excel.
