#!/usr/bin/env bash
# Gate check. With cargo: build champions-rs, run its tests and compare it with the Python engine and search. Then the full test
# suite. Exit non-zero on any failure.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"

"$PY" - <<'PYTHON'
import sys
if sys.version_info < (3, 12):
    sys.exit("Python 3.12 or newer is required: Rust parity reproduces 3.12's float summation")
PYTHON

CARGO="$("$PY" -c 'from champions import rustbin; print(rustbin.find_cargo() or "")')"
if [ -n "$CARGO" ]; then
    export PATH="$(dirname "$CARGO"):$PATH"
    "$PY" -m champions.rustbin >/dev/null                     # export the data and build, so no test meets a stale binary
    (cd rust && "$CARGO" test --release --quiet)
    "$PY" rust/compare.py parity --meta 100 --random 300
    "$PY" rust/compare.py restore-parity --meta 50 --random 150
    "$PY" rust/compare.py mcts-parity --positions 20
else
    echo "cargo not found: Rust build and parity skipped"
fi

"$PY" -m unittest discover -s tests -t . "$@"
