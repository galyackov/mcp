import { readFileSync } from "node:fs";

export type Transaction = {
  key: string; // stable id: date|amount|description#n (n counts identical rows) — does not depend on row order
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

function clean(s: string): string {
  return s.replace(AMOUNT, "").replace(DATE, "").replace(/\s+/g, " ").trim();
}

// How many lines after an amounts-only line we look for its date.
const MAX_SPLIT_DISTANCE = 3;

export type ParseResult = {
  transactions: Transaction[];
  warnings: string[]; // lines that looked like money but were not used — never skip silently
};

export function parseStatement(raw: string): ParseResult {
  const lines = raw.replace(DIRECTION_MARKS, "").split("\n");
  const transactions: Transaction[] = [];
  const warnings: string[] = [];

  // A transaction split over lines: amounts on one line, date + merchant a few lines later
  // (happens when the bank's side banner is printed next to the row).
  let pending: { amounts: RegExpExecArray[]; lineNo: number; between: string[] } | null = null;

  const push = (amounts: RegExpExecArray[], date: RegExpMatchArray, description: string) => {
    const [charged, original] = amounts; // pdftotext prints the charged amount first
    const [, dd, mm, yyyy] = date;
    transactions.push({
      key: "", // filled in at the end, once all rows are known
      date: `${yyyy}-${mm}-${dd}`,
      chargedAmount: toNumber(charged[2]),
      originalAmount: toNumber(original[2]),
      currency: CURRENCY[original[1]],
      description,
    });
  };

  lines.forEach((line, i) => {
    const lineNo = i + 1;
    const date = line.match(DATE);
    const amounts = [...line.matchAll(AMOUNT)];

    if (pending && lineNo - pending.lineNo > MAX_SPLIT_DISTANCE) {
      warnings.push(`line ${pending.lineNo}: amounts without a date nearby — dropped`);
      pending = null;
    }

    if (date && amounts.length === 2) {
      push(amounts, date, clean(line)); // normal one-line transaction
    } else if (!date && amounts.length === 2) {
      if (pending) warnings.push(`line ${pending.lineNo}: amounts without a date — dropped`);
      pending = { amounts, lineNo, between: [] };
    } else if (date && amounts.length === 0 && pending) {
      push(pending.amounts, date, clean([...pending.between, line].join(" ")));
      pending = null;
    } else if (pending) {
      pending.between.push(line);
    } else if (amounts.length > 0 && !/סה"כ/.test(line)) {
      warnings.push(`line ${lineNo}: has an amount but is not a transaction`);
    }
  });

  if (pending) warnings.push(`line ${pending.lineNo}: amounts without a date — dropped`);

  // Stable keys. Two identical rows (same date, amount, description) get #1 and #2 —
  // which is also exactly what a double charge looks like.
  const seen = new Map<string, number>();
  for (const t of transactions) {
    const base = `${t.date}|${t.chargedAmount.toFixed(2)}|${t.description}`;
    const n = (seen.get(base) ?? 0) + 1;
    seen.set(base, n);
    t.key = `${base}#${n}`;
  }

  return { transactions, warnings };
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

  const { transactions, warnings } = parseStatement(readFileSync(path, "utf8"));
  console.table(transactions);
  for (const w of warnings) console.warn("WARNING:", w);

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
