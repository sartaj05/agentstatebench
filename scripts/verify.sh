#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skip_demo=0
coverage=0

usage() {
    cat <<'EOF'
Usage: scripts/verify.sh [--skip-demo] [--coverage]

Runs linting, tests, and the isolated local demo workflow.
EOF
}

while (($# > 0)); do
    case "$1" in
        --skip-demo) skip_demo=1 ;;
        --coverage) coverage=1 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

cd "$repo_root"
temp_root="$(mktemp -d "${TMPDIR:-/tmp}/agentstatebench-verify.XXXXXX")"
cleanup() {
    rm -rf "$temp_root"
}
trap cleanup EXIT

echo "Running Ruff..."
ruff check .

echo "Running tests..."
if ((coverage)); then
    python -m pytest --cov=agentstatebench --cov-report=term-missing
else
    python -m pytest
fi

if (( ! skip_demo )); then
    echo "Running isolated demo..."
    python -m agentstatebench demo \
        --output "$temp_root/demo.json" \
        --html-output "$temp_root/demo.html"
    test -s "$temp_root/demo.json"
    test -s "$temp_root/demo.html"
fi

echo "Verification passed."
