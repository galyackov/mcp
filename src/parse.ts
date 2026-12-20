import { readFileSync } from "node:fs";

export type Transaction = {
  date: string; // ISO, e.g. "2026-08-25"
  chargedAmount: number; // what is charged this month, in ILS
  originalAmount: number; // the full deal amount, in its own currency
  currency: string; // "ILS" | "USD" | "EUR"
  description: string; // the rest of the line: merchant, branch, details (mixed by RTL order)
};

// Invisible Unicode marks that set text direction (LRM, RLM, LRE, RLE, PDF, LRO, RLO).
const DIRECTION_MARKS = /[\u200E\u200F\u202A-\u202E]/g;

// A transaction date: dd/mm/yyyy. The statement total uses dd/mm/yy, so it does not match.
const DATE = /\b(\d{2})\/(\d{2})\/(\d{4})\b/;

// An amount: currency sign, optional space, number like 1,164.60 (maybe negative for refunds).
const AMOUNT = /(₪|\$|EU)\s?(-?[\d,]+\.\d{2})/g;

const CURRENCY: Record<string, string> = { "₪": "ILS", $: "USD", EU: "EUR" };

function toNumber(s: string): number {
  return Number(s.replace(/,/g, ""));
}

export function parseStatement(raw: string): Transaction[] {
  const lines = raw.replace(DIRECTION_MARKS, "").split("\n");
  const transactions: Transaction[] = [];

  for (const line of lines) {
    const date = line.match(DATE);
    if (!date) continue; // headers, continuation lines, statement total

    const amounts = [...line.matchAll(AMOUNT)];
    if (amounts.length !== 2) continue; // a transaction line has charged + original amount

    const [charged, original] = amounts; // pdftotext prints the charged amount first
    const [, dd, mm, yyyy] = date;

    const description = line
      .replace(AMOUNT, "")
      .replace(DATE, "")
      .replace(/\s+/g, " ")
      .trim();

    transactions.push({
      date: `${yyyy}-${mm}-${dd}`,
      chargedAmount: toNumber(charged[2]),
      originalAmount: toNumber(original[2]),
      currency: CURRENCY[original[1]],
      description,
    });
  }

  return transactions;
}

// Sum in agorot (whole numbers) to avoid 0.1 + 0.2 = 0.30000000000000004.
export function totalCharged(transactions: Transaction[]): number {
  const agorot = transactions.reduce((sum, t) => sum + Math.round(t.chargedAmount * 100), 0);
  return agorot / 100;
}

// Run directly: node src/parse.ts <file.txt> [expected total]
if (import.meta.main) {
  const [path, expected] = process.argv.slice(2);
  if (!path) {
    console.error("Usage: node src/parse.ts <statement.txt> [expected total]");
    process.exit(1);
  }

  const transactions = parseStatement(readFileSync(path, "utf8"));
  console.table(transactions);

  const total = totalCharged(transactions);
  console.log(`${transactions.length} transactions, total charged: ${total.toFixed(2)}`);

  if (expected) {
    const want = toNumber(expected);
    if (Math.round(total * 100) === Math.round(want * 100)) {
      console.log(`OK: matches the statement total ${want.toFixed(2)}`);
    } else {
      console.error(`MISMATCH: statement says ${want.toFixed(2)}, parsed ${total.toFixed(2)}`);
      process.exitCode = 1;
    }
  }
}
