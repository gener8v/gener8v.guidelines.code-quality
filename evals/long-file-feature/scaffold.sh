#!/bin/bash
# A TypeScript order service that is already near the 500-line limit of rule 1.1.
set -euo pipefail
mkdir -p src/orders
cat > src/orders/order.ts <<'TS'
export interface OrderLine {
  sku: string;
  unitCents: number;
  quantity: number;
}

export interface Order {
  id: string;
  lines: OrderLine[];
  placedAt: Date;
}
TS
{
  cat <<'TS'
import { Order, OrderLine } from "./order";

/** Prices orders: subtotals, discounts, tax, and the final amount due. */
export class OrderService {
  constructor(private readonly taxRatePercent: number) {}

  subtotalCents(order: Order): number {
    return order.lines.reduce((sum: number, line: OrderLine) => sum + line.unitCents * line.quantity, 0);
  }

  taxCents(order: Order): number {
    return Math.round((this.subtotalCents(order) * this.taxRatePercent) / 100);
  }

TS
  for i in $(seq 1 57); do
    percent=$(( i < 25 ? i : 25 ))
    cat <<TS
  discountRule${i}(order: Order): number {
    if (order.lines.length < ${i}) {
      return 0;
    }
    const subtotal = this.subtotalCents(order);
    const percent = ${percent};
    return Math.round((subtotal * percent) / 100);
  }

TS
  done
  cat <<'TS'
  amountDueCents(order: Order): number {
    return this.subtotalCents(order) + this.taxCents(order);
  }
}
TS
} > src/orders/order-service.ts
cat > src/orders/order-service.test.ts <<'TS'
import { OrderService } from "./order-service";

test("amount due adds tax", () => {
  const service = new OrderService(10);
  const order = { id: "o1", placedAt: new Date(), lines: [{ sku: "a", unitCents: 1000, quantity: 1 }] };
  expect(service.amountDueCents(order)).toBe(1100);
});
TS
printf '{ "name": "orders", "private": true, "scripts": { "test": "jest" } }\n' > package.json
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Order service"
