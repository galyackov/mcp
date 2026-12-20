// Build a labeling template (data/gold.csv) from one saved run.
// Most rows are prefilled with the agent's category, to save time.
// BLIND_COUNT random rows are left empty, so the user labels them without seeing the agent's answer.
// Comparing those blind labels with the agent shows how much the prefilled answer pulls the labeler.
//
// Usage: node src/make-gold.ts data/runs/<run>.json [data/gold.csv]

import { existsSync, readFileSync, writeFileSync } from "node:fs";

const BLIND_COUNT = 10;

type RunResult = { key: string; date: string; chargedAmount: number; description: string; category: string };

const [runPath, outPath = "data/gold.csv"] = process.argv.slice(2);
if (!runPath) {
  console.error("Usage: node src/make-gold.ts data/runs/<run>.json [data/gold.csv]");
  process.exit(1);
}
if (existsSync(outPath)) {
  // Labels are hand work. Never overwrite them by accident.
  console.error(`${outPath} already exists. Not overwriting your labels. Pass another output path.`);
  process.exit(1);
}

const run = JSON.parse(readFileSync(runPath, "utf8")) as { results: RunResult[] };
const rows = run.results;

// Pick BLIND_COUNT random rows (Fisher-Yates shuffle of the indexes, take the first ones).
const order = rows.map((_, i) => i);
for (let i = order.length - 1; i > 0; i--) {
  const j = Math.floor(Math.random() * (i + 1));
  [order[i], order[j]] = [order[j], order[i]];
}
const blind = new Set(order.slice(0, Math.min(BLIND_COUNT, rows.length)));

// CSV cell: wrap in quotes, double any quote inside (Hebrew names like בע"מ have quotes).
const cell = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;

const header = ["key", "date", "amount", "description", "agent_category", "category", "blind", "note"];
const lines = rows.map((r, i) => {
  const isBlind = blind.has(i);
  return [
    r.key,
    r.date,
    r.chargedAmount.toFixed(2),
    r.description,
    isBlind ? "" : r.category, // what the agent said — hidden for blind rows
    isBlind ? "" : r.category, // YOUR label: prefilled, fix it where the agent was wrong
    isBlind ? "1" : "0",
    "",
  ]
    .map(cell)
    .join(",");
});

// The BOM (\uFEFF) at the start tells Excel the file is UTF-8, so Hebrew shows correctly.
writeFileSync(outPath, "\uFEFF" + [header.join(","), ...lines].join("\n") + "\n");
console.log(`wrote ${outPath}: ${rows.length} rows, ${blind.size} blind`);
