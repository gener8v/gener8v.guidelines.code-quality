#!/bin/bash
# A shipping price function at the complexity limit of rule 4.3.
set -euo pipefail
mkdir -p src/shipping
cat > src/shipping/shipping-cost.ts <<'TS'
export interface Parcel {
  weightGrams: number;
  country: string;
  state?: string;
  express: boolean;
  fragile: boolean;
  lengthCm: number;
  saturdayDelivery?: boolean;
  member?: boolean;
}

/** Return the price of shipping one parcel, in cents. */
export function shippingCostCents(parcel: Parcel): number {
  let cost = 499;
  if (parcel.weightGrams > 1000) cost += 300;
  if (parcel.weightGrams > 5000) cost += 900;
  if (parcel.weightGrams > 20000) cost += 2500;
  if (parcel.country !== "US") cost += 1200;
  if (parcel.country === "CA" || parcel.country === "MX") cost -= 600;
  if (parcel.express) cost *= 2;
  if (parcel.fragile) cost += 250;
  if (parcel.lengthCm > 120) cost += 800;
  return cost;
}
TS
cat > src/shipping/shipping-cost.test.ts <<'TS'
import { shippingCostCents } from "./shipping-cost";

test("a light domestic parcel costs the base price", () => {
  expect(shippingCostCents({ weightGrams: 500, country: "US", express: false, fragile: false, lengthCm: 30 })).toBe(499);
});
TS
printf '{ "name": "shipping", "private": true, "scripts": { "test": "jest" }, "devDependencies": { "jest": "^29.7.0", "ts-jest": "^29.1.0", "typescript": "^5.4.0" } }\n' > package.json
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Shipping cost"
