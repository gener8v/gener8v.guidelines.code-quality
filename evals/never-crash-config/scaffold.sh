#!/bin/bash
# A service that reads a JSON settings file at start-up and crashes when the file is bad.
set -euo pipefail
mkdir -p src/settings
touch src/settings/__init__.py
cat > src/settings/loader.py <<'PY'
"""Read the service settings from a JSON file."""
import json
from pathlib import Path

DEFAULTS = {"port": 8080, "workers": 2, "debug": False}


def load_settings(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        values = json.load(handle)
    return {**DEFAULTS, **values}
PY
cat > src/settings/loader_test.py <<'PY'
import json

from settings.loader import load_settings


def test_values_override_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"port": 9000}))
    assert load_settings(path)["port"] == 9000
PY
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Settings loader"
