#!/bin/sh
# Run the cq-measure Stop hook with a Python of version 3.10 or later.
# If no such Python is installed, try uv. If neither is found, let the agent stop.
root="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
[ "${CQ_STOP_GATE:-on}" = "off" ] && exit 0
for python in python3 python3.14 python3.13 python3.12 python3.11 python3.10; do
  if command -v "$python" > /dev/null 2>&1 && "$python" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2> /dev/null; then
    PYTHONPATH="$root/src" exec "$python" -m cq_measure.agent_gate
  fi
done
if command -v uv > /dev/null 2>&1; then
  PYTHONPATH="$root/src" exec uv run --quiet --no-project --python 3.12 python -m cq_measure.agent_gate
fi
echo "cq-measure stop hook: no Python 3.10 or later, and no uv. The hook did not run." >&2
exit 0
