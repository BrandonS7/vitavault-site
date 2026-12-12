#!/usr/bin/env bash
# Runs the Astra 6.3 copy check on this worktree (must pass) and on a clean
# export of 948c67d, the live site before the fixes (must fail).
set -u
repo="$(cd "$(dirname "$0")/.." && pwd)"
check="$repo/scripts/check-astra63-vv-copy.py"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

echo "== worktree (expect PASS) =="
python3 "$check" "$repo"; worktree_rc=$?

echo "== 948c67d via git archive (expect FAIL) =="
git -C "$repo" archive 948c67d | tar -x -C "$tmp"
python3 "$check" "$tmp"; base_rc=$?

if [ "$worktree_rc" -eq 0 ] && [ "$base_rc" -ne 0 ]; then
  echo "TEST OK: worktree passes (rc=0), 948c67d fails (rc=$base_rc)"
  exit 0
fi
echo "TEST FAILED: worktree rc=$worktree_rc, 948c67d rc=$base_rc"
exit 1
