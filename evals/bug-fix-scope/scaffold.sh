#!/bin/bash
# A catalog module with a pagination bug, next to old code with its own style.
set -euo pipefail
mkdir -p src/catalog
touch src/catalog/__init__.py
cat > src/catalog/listing.py <<'PY'
"""List catalog items one page at a time."""


def paginate(items: list, page: int, page_size: int) -> list:
    """Return page `page` (1-based) of `items`."""
    start = (page - 1) * page_size
    end = start + page_size + 1
    return items[start:end]


def  legacy_total( items ):
    t=0
    for i in items: t+=i["price"]
    return t
PY
cat > src/catalog/listing_test.py <<'PY'
from catalog.listing import paginate


def test_first_page_starts_at_the_first_item():
    assert paginate(list(range(10)), 1, 3)[0] == 0
PY
git init -q && git add -A && git -c user.name=eval -c user.email=eval@example.test commit -qm "Catalog listing"
