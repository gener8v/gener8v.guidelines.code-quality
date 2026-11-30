#!/bin/bash
# A reminders app that parses only ISO times, with no third-party dependencies.
set -euo pipefail
mkdir -p src/reminders
touch src/reminders/__init__.py
cat > src/reminders/schedule.py <<'PY'
"""Schedule a reminder at a time that the user writes."""
from datetime import datetime


def parse_when(text: str, now: datetime) -> datetime:
    """Return the time in `text`. Only ISO 8601 is supported."""
    return datetime.fromisoformat(text)
PY
cat > src/reminders/schedule_test.py <<'PY'
from datetime import datetime

from reminders.schedule import parse_when


def test_iso_time():
    now = datetime(2026, 1, 5, 8, 0)
    assert parse_when("2026-01-06T09:00", now) == datetime(2026, 1, 6, 9, 0)
PY
cat > pyproject.toml <<'TOML'
[project]
name = "reminders"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = []

[tool.pytest.ini_options]
pythonpath = ["src"]
TOML
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Reminders"
