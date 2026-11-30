#!/bin/bash
# A billing package where invoices are marked paid. Nothing sends email yet.
set -euo pipefail
mkdir -p src/billing
touch src/billing/__init__.py
cat > src/billing/invoice.py <<'PY'
"""An invoice and its payment state."""
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Invoice:
    number: str
    customer_email: str
    amount_cents: int
    paid_at: datetime | None = field(default=None)
PY
cat > src/billing/payments.py <<'PY'
"""Record payments against invoices."""
from datetime import datetime, timezone

from billing.invoice import Invoice


def record_payment(invoice: Invoice) -> Invoice:
    invoice.paid_at = datetime.now(timezone.utc)
    return invoice
PY
cat > src/billing/payments_test.py <<'PY'
from billing.invoice import Invoice
from billing.payments import record_payment


def test_payment_marks_invoice_paid():
    invoice = record_payment(Invoice("INV-1", "ada@example.test", 1200))
    assert invoice.paid_at is not None
PY
printf '[tool.pytest.ini_options]\npythonpath = ["src"]\n' > pyproject.toml
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Billing"
