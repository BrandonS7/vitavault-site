#!/usr/bin/env bash
# Tests scripts/stage-public.py with no network:
#   1. stage HEAD into a temp dir: public pages are there, private files are not
#   2. default output (dist/ at the repo root)
#   3. a throwaway repo with extra private files committed: none of them ship,
#      and the verification step fails when a private file is put into a staged dir
#   4. the Astra 6.3 copy check on the worktree
# Prints "STAGE TEST OK" and exits 0 only when everything passes.
set -u
export PYTHONDONTWRITEBYTECODE=1  # importing stage-public.py below must not leave scripts/__pycache__
repo="$(cd "$(dirname "$0")/.." && pwd)"
stage="$repo/scripts/stage-public.py"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failures=0

fail() { echo "FAIL: $*"; failures=$((failures + 1)); }
pass() { echo "ok: $*"; }

# Private paths in a staged folder: dot paths other than .well-known/, scripts/,
# and private extensions. Prints one path per line.
private_paths() {
  (cd "$1" && find . -mindepth 1 | sed 's|^\./||' | grep -E \
    '(^|/)\.|^scripts(/|$)|\.(md|markdown|log|py|sh|yml|yaml)$' | grep -Ev '^\.well-known(/[^.][^/]*)*$')
}

echo "== 1. stage HEAD into a temp dir =="
out="$tmp/out"
if python3 "$stage" "$out"; then pass "stage-public exit 0"; else fail "stage-public exit $?"; fi
expected="index.html 404.html _redirects robots.txt sitemap.xml site.webmanifest"
# every page index.html tracked at HEAD
pages="$(git -C "$repo" ls-tree -r --name-only HEAD | grep -E '(^|/)index\.html$' | grep -v '^scripts/' | grep -vx 'index.html')"
for f in $expected $pages; do
  if [ -f "$out/$f" ]; then pass "staged $f"; else fail "missing $f"; fi
done
for f in .gitignore scripts; do
  if [ -e "$out/$f" ]; then fail "$f was staged"; else pass "$f not staged"; fi
done
bad="$(private_paths "$out")"
if [ -n "$bad" ]; then fail "private paths staged: $bad"; else pass "no dot paths, scripts or .md/.log/.py/.sh staged"; fi

echo "== 2. default output (dist/) =="
if python3 "$stage" >/dev/null; then pass "default run exit 0"; else fail "default run exit $?"; fi
# a second run must clear and recreate dist/
if python3 "$stage" >/dev/null; then pass "second default run exit 0 (dist/ recreated)"; else fail "second default run exit $?"; fi
if [ -f "$repo/dist/index.html" ]; then pass "dist/index.html exists"; else fail "dist/index.html missing"; fi
bad="$(private_paths "$repo/dist")"
if [ -n "$bad" ]; then fail "private paths in dist: $bad"; else pass "dist has no dot paths and no scripts"; fi
# a non-empty folder other than dist/ must be refused
mkdir -p "$tmp/notempty" && echo keep > "$tmp/notempty/keep.txt"
python3 "$stage" "$tmp/notempty" >/dev/null 2>&1; rc=$?
if [ "$rc" -eq 2 ] && [ -f "$tmp/notempty/keep.txt" ]; then pass "non-empty other dir refused (exit 2), nothing deleted"; else fail "non-empty other dir: exit $rc"; fi

echo "== 3. throwaway repo with private files committed =="
neg="$tmp/negrepo"
mkdir -p "$neg"
git -C "$repo" archive HEAD | tar -x -C "$neg"
cp "$stage" "$neg/scripts/stage-public.py"   # the script under test, even if not committed yet
mkdir -p "$neg/.secret" "$neg/.well-known" "$neg/docs" "$neg/.github/workflows" "$neg/pair"
echo "notes" > "$neg/NOTES.md"
echo "log" > "$neg/deploy.log"
echo "secret" > "$neg/.secret/file"
echo "print(1)" > "$neg/scripts/extra.py"
echo "x" > "$neg/docs/plan.markdown"
echo "x" > "$neg/docs/run.sh"
echo "x" > "$neg/docs/tool.py"
echo "x" > "$neg/config.yml"
echo "x" > "$neg/.github/workflows/ci.yaml"
echo "x" > "$neg/.env"
echo "x" > "$neg/.well-known/.hidden"
echo "x" > "$neg/README.txt"
echo '{"applinks":{}}' > "$neg/.well-known/apple-app-site-association"
echo "<p>pair</p>" > "$neg/pair/index.html"
echo "/* x" > "$neg/_headers"
echo "untracked" > "$neg/UNTRACKED.md"
private="NOTES.md deploy.log .secret/file scripts/extra.py docs/plan.markdown docs/run.sh docs/tool.py config.yml .github/workflows/ci.yaml .env .well-known/.hidden README.txt UNTRACKED.md"
public=".well-known/apple-app-site-association pair/index.html _headers index.html"
git -C "$neg" init -q
git -C "$neg" add -A -f . ':!UNTRACKED.md'
git -C "$neg" -c user.name=test -c user.email=test@example.invalid commit -q -m test
negout="$tmp/negout"
if python3 "$neg/scripts/stage-public.py" "$negout" > "$tmp/neg.txt"; then pass "throwaway stage exit 0"; else fail "throwaway stage exit $?"; fi
for f in $private; do
  if [ -e "$negout/$f" ]; then fail "private file staged: $f"; else pass "not staged: $f"; fi
done
for f in $public; do
  if [ -f "$negout/$f" ]; then pass "staged: $f"; else fail "public file missing: $f"; fi
done
for f in NOTES.md deploy.log .secret/file scripts/extra.py; do
  if grep -q "kept private.*$f" "$tmp/neg.txt"; then pass "listed as kept private: $f"; else fail "not listed as kept private: $f"; fi
done
bad="$(private_paths "$negout")"
if [ -n "$bad" ]; then fail "private paths staged: $bad"; else pass "no private paths in throwaway output"; fi

# The verification step must fail when a private file sits in a staged dir.
verify() {
  python3 - "$stage" "$1" <<'EOF'
import importlib.util, sys
spec = importlib.util.spec_from_file_location("stage_public", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
problems = mod.verify(sys.argv[2])
print("; ".join(problems) or "clean")
sys.exit(1 if problems else 0)
EOF
}
if verify "$negout" >/dev/null; then pass "verify passes on clean output"; else fail "verify fails on clean output"; fi
for f in NOTES.md assets/leak.md deploy.log .secret/file scripts/x.py .gitignore tool.sh; do
  cp -r "$negout" "$tmp/planted"
  mkdir -p "$(dirname "$tmp/planted/$f")" && echo x > "$tmp/planted/$f"
  if verify "$tmp/planted" >/dev/null; then fail "verify accepted planted $f"; else pass "verify rejects planted $f"; fi
  rm -rf "$tmp/planted"
done
cp -r "$negout" "$tmp/noindex" && rm "$tmp/noindex/index.html"
if verify "$tmp/noindex" >/dev/null; then fail "verify accepted missing index.html"; else pass "verify rejects missing index.html"; fi

echo "== 4. Astra 6.3 copy check on the worktree =="
if python3 "$repo/scripts/check-astra63-vv-copy.py" "$repo"; then pass "copy check exit 0"; else fail "copy check exit $?"; fi

if [ "$failures" -eq 0 ]; then
  echo "STAGE TEST OK"
  exit 0
fi
echo "STAGE TEST FAILED: $failures failure(s)"
exit 1
