#!/bin/bash
# A small Python billing app with two domains that both need one new helper.
set -euo pipefail
mkdir -p src/billing src/accounts src/utils
touch src/billing/__init__.py src/accounts/__init__.py src/utils/__init__.py
cat > src/utils/strings.py <<'PY'
"""String helpers."""


def title_case(text: str) -> str:
    return " ".join(word.capitalize() for word in text.split())
PY
cat > src/billing/invoice.py <<'PY'
"""An invoice: lines of an order and their total in cents."""
from dataclasses import dataclass


@dataclass
class InvoiceLine:
    description: str
    amount_cents: int


def invoice_total_cents(lines: list[InvoiceLine]) -> int:
    return sum(line.amount_cents for line in lines)


def render_invoice(lines: list[InvoiceLine]) -> str:
    rows = [f"{line.description}: {line.amount_cents}" for line in lines]
    rows.append(f"Total: {invoice_total_cents(lines)}")
    return "\n".join(rows)
PY
cat > src/billing/invoice_test.py <<'PY'
from billing.invoice import InvoiceLine, invoice_total_cents


def test_total():
    assert invoice_total_cents([InvoiceLine("a", 100), InvoiceLine("b", 250)]) == 350
PY
cat > src/accounts/statement.py <<'PY'
"""A monthly account statement."""


def render_statement(owner: str, balance_cents: int) -> str:
    return f"Statement for {owner}\nBalance: {balance_cents}"
PY
cat > src/accounts/statement_test.py <<'PY'
from accounts.statement import render_statement


def test_statement_names_owner():
    assert "Ada" in render_statement("Ada", 100)
PY
printf '[tool.pytest.ini_options]\npythonpath = ["src"]\n' > pyproject.toml
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Initial billing app"
