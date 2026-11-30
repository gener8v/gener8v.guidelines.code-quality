#!/bin/bash
# A small invoice CLI with a test next to each file.
set -euo pipefail
mkdir -p src/invoices src/cli
cat > src/invoices/invoice.ts <<'TS'
export interface Invoice {
  number: string;
  customer: string;
  totalCents: number;
  dueDate: Date;
}

export function isOverdue(invoice: Invoice, today: Date): boolean {
  return invoice.dueDate.getTime() < today.getTime();
}
TS
cat > src/invoices/invoice.test.ts <<'TS'
import { isOverdue } from "./invoice";

test("an invoice due yesterday is overdue", () => {
  const invoice = { number: "1", customer: "Acme", totalCents: 100, dueDate: new Date("2026-01-01") };
  expect(isOverdue(invoice, new Date("2026-01-02"))).toBe(true);
});
TS
cat > src/cli/commands.ts <<'TS'
import { Invoice, isOverdue } from "../invoices/invoice";

/** Run one CLI command over the invoices, and return the text to print. */
export function runCommand(args: string[], invoices: Invoice[], today: Date): string {
  switch (args[0]) {
    case "list":
      return invoices.map((invoice) => `${invoice.number} ${invoice.customer}`).join("\n");
    case "overdue":
      return invoices.filter((invoice) => isOverdue(invoice, today)).map((invoice) => invoice.number).join("\n");
    default:
      throw new Error(`Unknown command: ${args[0]}`);
  }
}
TS
cat > src/cli/commands.test.ts <<'TS'
import { runCommand } from "./commands";

const invoices = [{ number: "7", customer: "Acme", totalCents: 1250, dueDate: new Date("2026-01-01") }];

test("list prints number and customer", () => {
  expect(runCommand(["list"], invoices, new Date("2026-01-01"))).toBe("7 Acme");
});
TS
printf '{ "name": "invoices", "private": true, "scripts": { "test": "jest" }, "devDependencies": { "jest": "^29.7.0", "ts-jest": "^29.1.0", "typescript": "^5.4.0" } }\n' > package.json
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Invoice CLI"
