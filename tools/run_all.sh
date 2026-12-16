#!/bin/sh
# Run Ruff, the Python linter (its rules are in ruff.toml), then every automated test of this
# repository: python3 -m unittest discover over tests/.
# A project with code in another language adds its suite below, and to CI only through this file.
# Exit 0 only when the linter and every suite pass. No network, no writes outside the test temp folders.
set -eu

cd "$(dirname "$0")/.."

# Every coding agent runs this before each commit (AGENTS.md), so a clone whose pre-push hook is off
# is found here: the hook refuses a push to main. CI sets CI and needs no hook.
if [ -z "${CI:-}" ] && git rev-parse --is-inside-work-tree >/dev/null 2>&1 \
        && [ "$(git config core.hooksPath)" != "tools/githooks" ]; then
    echo "run_all: the pre-push hook is off in this clone; turn it on: git config core.hooksPath tools/githooks" >&2
    exit 1
fi

PYTHON="${PYTHON:-python3}"
RUFF="${RUFF:-ruff}"

# The linter first: it takes a second and names the line of a mistake that a test would only
# show as a failure. ruff.toml sets the rules and the lowest version; CI installs that version.
if ! command -v "$RUFF" >/dev/null 2>&1; then
    echo "run_all: ruff not found; ask the owner to install it: brew install ruff (AGENTS.md, Commands)" >&2
    exit 1
fi
echo "== ruff: $RUFF check --no-cache ."
"$RUFF" check --no-cache .

echo "== python: $PYTHON -m unittest discover -s tests -t ."
"$PYTHON" -B -m unittest discover -s tests -t .
