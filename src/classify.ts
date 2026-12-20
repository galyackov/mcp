import Anthropic from "@anthropic-ai/sdk";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { parseStatement } from "./parse.ts";

const MODEL = "claude-haiku-5-5";
const MAX_TURNS = 6; // 25 transactions usually need 1-3 turns; the rest is room for fixing errors

const CATEGORIES = [
  "groceries",
  "restaurants",
  "housing",
  "communication",
  "subscriptions",
  "travel",
  "transport",
  "shopping",
  "health",
  "transfers",
  "other",
];

type Classification = {
  id: number;
  category: string;
  merchant: string;
  needs_review: boolean;
  reason: string;
};

// ---------- input ----------
const startedAt = new Date().toISOString().replace(/[:.]/g, "-");
const path = process.argv[2] ?? "data/cal.txt";
const { transactions, warnings } = parseStatement(readFileSync(path, "utf8"));
if (warnings.length > 0) {
  console.error("Input has parse warnings, fix them first:", warnings);
  process.exit(1);
}

// ---------- tool ----------
const tools: Anthropic.Tool[] = [
  {
    name: "classify_transaction",
    description:
      "Record the category of ONE transaction. Call it once for every transaction id. " +
      "You may call it for many transactions in the same response.",
    input_schema: {
      type: "object",
      properties: {
        id: { type: "integer", description: "The transaction id from the list" },
        category: { type: "string", enum: CATEGORIES },
        merchant: { type: "string", description: "The business name, cleaned up, as you understand it" },
        needs_review: { type: "boolean", description: "true if you are not sure about the category" },
        reason: { type: "string", description: "One short sentence: why this category" },
      },
      required: ["id", "category", "merchant", "needs_review", "reason"],
    },
  },
];

const system = `You classify credit card transactions of one person in Israel.
Each line is: id | date | amount charged in ILS | raw description from the card statement.
The raw description is messy: it mixes the business name, the card company's own branch label,
installment info, currency conversion notes and card details. Find the business in it.

Classify every transaction with the classify_transaction tool, exactly once per id.
Rules:
- Category is by the type of business, not by where it happened (a restaurant abroad is "restaurants").
- groceries = food bought for home (supermarket, bakery, deli). restaurants = eating or drinking out.
- transfers = money sent to a person (e.g. Bit, PayBox).
- Use "other" only if no other category fits.
- If you are not sure, still pick the best category and set needs_review to true.`;

const list = transactions
  .map((t, id) => `${id} | ${t.date} | ${t.chargedAmount.toFixed(2)} | ${t.description}`)
  .join("\n");

// ---------- the agent loop ----------
const client = new Anthropic();
const messages: Anthropic.MessageParam[] = [{ role: "user", content: list }];
const results = new Map<number, Classification>();
const rejectedCalls: { turn: number; input: unknown; error: string }[] = [];
const usage = { input_tokens: 0, output_tokens: 0 };
let turns = 0;
let stoppedBy = "max_turns";

function check(input: Classification): string | null {
  if (!Number.isInteger(input.id) || input.id < 0 || input.id >= transactions.length) {
    return `id ${input.id} does not exist. Valid ids are 0..${transactions.length - 1}.`;
  }
  if (results.has(input.id)) return `id ${input.id} is already classified. Do not classify it twice.`;
  if (!CATEGORIES.includes(input.category)) {
    return `category "${input.category}" is not allowed. Use one of: ${CATEGORIES.join(", ")}.`;
  }
  return null;
}

for (let turn = 1; turn <= MAX_TURNS; turn++) {
  turns = turn;
  const response = await client.messages.create({
    model: MODEL,
    max_tokens: 8000,
    system,
    tools,
    messages,
  });
  messages.push({ role: "assistant", content: response.content });
  usage.input_tokens += response.usage.input_tokens;
  usage.output_tokens += response.usage.output_tokens;

  const toolUses = response.content.filter((b) => b.type === "tool_use");
  console.log(
    `turn ${turn}: stop_reason=${response.stop_reason}, tool calls=${toolUses.length}, ` +
      `tokens in=${response.usage.input_tokens} out=${response.usage.output_tokens}`,
  );

  if (response.stop_reason !== "tool_use") {
    stoppedBy = response.stop_reason ?? "unknown";
    break;
  }

  const toolResults: Anthropic.ToolResultBlockParam[] = [];
  for (const block of toolUses) {
    const input = block.input as Classification; // a promise to TypeScript, not a check — check() does that
    const error = check(input);
    if (error) {
      rejectedCalls.push({ turn, input, error });
      console.warn(`  REJECTED (turn ${turn}): ${JSON.stringify(input)} -> ${error}`);
      toolResults.push({ type: "tool_result", tool_use_id: block.id, content: error, is_error: true });
    } else {
      results.set(input.id, input);
      toolResults.push({ type: "tool_result", tool_use_id: block.id, content: `ok: ${input.id} saved` });
    }
  }
  messages.push({ role: "user", content: toolResults });
}

// ---------- report ----------
console.table(
  transactions.map((t, id) => {
    const r = results.get(id);
    return {
      id,
      amount: t.chargedAmount,
      merchant: r?.merchant ?? "",
      category: r?.category ?? "MISSING",
      review: r?.needs_review ? "?" : "",
      reason: r?.reason ?? "",
    };
  }),
);

const missing = transactions.map((_, id) => id).filter((id) => !results.has(id));
const other = [...results.values()].filter((r) => r.category === "other").length;
const review = [...results.values()].filter((r) => r.needs_review).length;

console.log(`stopped by: ${stoppedBy} after ${turns} turn(s)`);
console.log(`classified ${results.size}/${transactions.length}, rejected calls: ${rejectedCalls.length}`);
console.log(`needs_review: ${review}, other: ${other}`);
if (missing.length > 0) {
  console.error(`MISSING: ids never classified: ${missing.join(", ")}`);
  process.exitCode = 1;
}

// ---------- save the run ----------
// Everything needed to read, compare or replay this run later. data/ is private (in .gitignore).
const run = {
  startedAt,
  model: MODEL,
  input: path,
  categories: CATEGORIES,
  system,
  stoppedBy,
  turns,
  usage,
  rejectedCalls,
  results: transactions.map((t, id) => ({ ...t, ...(results.get(id) ?? { category: "MISSING" }), id })),
};
mkdirSync("data/runs", { recursive: true });
const runFile = `data/runs/${startedAt}.json`;
writeFileSync(runFile, JSON.stringify(run, null, 2));
console.log(`saved: ${runFile}`);
