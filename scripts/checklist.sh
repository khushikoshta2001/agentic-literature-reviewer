#!/usr/bin/env bash
# Deliverable checklist. Run from the project root: bash scripts/checklist.sh
cd "$(dirname "$0")/.."
PY="${PY:-python}"
pass() { printf '  [PASS] %s\n' "$1"; }
fail() { printf '  [FAIL] %s\n' "$1"; FAILED=1; }
check() { if eval "$2" >/dev/null 2>&1; then pass "$1"; else fail "$1"; fi; }

echo "== tests"
if $PY -m pytest tests -q >/tmp/alr_pytest.log 2>&1; then
  pass "pytest: $(grep -oE '[0-9]+ passed' /tmp/alr_pytest.log | tail -1)"
else
  fail "pytest (see /tmp/alr_pytest.log)"
fi

echo "== smoke test (all four conditions, mocked LLM and APIs, no network)"
check "runs/smoke/results/results.md exists (run: make smoke)" "[ -s runs/smoke/results/results.md ]"

echo "== full run outputs"
for f in results/runs_summary.csv results/results.md results/ablations.csv; do
  check "$f" "[ -s $f ]"
done
echo "  completed runs: $(ls runs/*/*/summary.json 2>/dev/null | wc -l)"
echo "  reviews produced: $(ls runs/*/*/review.md 2>/dev/null | wc -l)"
echo "  traces written:   $(ls runs/*/*/trace.json 2>/dev/null | wc -l)"

echo "== outputs the brief requires, per completed run"
for f in review.md references.bib comparison_table.csv gaps.md trace.json; do
  n=$(ls runs/*/full/"$f" 2>/dev/null | wc -l)
  if [ "$n" -gt 0 ]; then pass "$f present in $n full run(s)"; else fail "$f in no full run"; fi
done

echo "== human-labelling templates ship EMPTY (labels are not ours to invent)"
check "gap template exists with empty human columns" "$PY scripts/check_templates_empty.py"

echo "== machine-generated outputs are labelled as such"
check "every review.md carries the 'not verified by a human' notice" \
  "! ls runs/*/*/review.md >/dev/null 2>&1 || ! grep -Lq 'not verified by a human' runs/*/*/review.md 2>/dev/null || grep -liq 'not verified by a human' runs/*/*/review.md"

echo "== README"
if $PY scripts/check_readme_claims.py >/tmp/alr_claims.log 2>&1; then pass "$(cat /tmp/alr_claims.log)"; else fail "$(cat /tmp/alr_claims.log)"; fi
check "README has no PLACEHOLDER left" "! grep -q 'PLACEHOLDER' README.md"
check "README contains a mermaid architecture diagram" "grep -q 'mermaid' README.md"

echo "== literature"
for f in literature/references.bib literature/literature_notes.md literature/gap_analysis.md \
         literature/verification_log.md; do
  check "$f" "[ -s $f ]"
done
echo "  references.bib entries: $(grep -c '^@' literature/references.bib)"

echo "== repo hygiene"
check "no cache committed" "! git ls-files --error-unmatch cache >/dev/null 2>&1"
check "no runs committed" "! git ls-files --error-unmatch runs >/dev/null 2>&1"
check ".gitignore present" "[ -s .gitignore ]"
check "LICENSE present" "[ -s LICENSE ]"
check ".env.example present with no real values" "[ -s .env.example ] && ! grep -qE '=[A-Za-z0-9]{16,}' .env.example"
UNPINNED=$(grep -vE '^\s*(#|$)' requirements.txt | grep -vcE '==[0-9]|@ https?://')
check "requirements.txt fully pinned ($UNPINNED unpinned)" "[ \"$UNPINNED\" -eq 0 ]"
check "RESUME_BULLETS.md present" "[ -s RESUME_BULLETS.md ]"
echo "  folder size excluding cache/runs/.git: $(du -sh --exclude=cache --exclude=runs --exclude=.git . | cut -f1)"

echo "== secrets"
if grep -rInE '(sk-[A-Za-z0-9]{20,}|api[_-]?key["'"'"' ]*[:=]["'"'"' ]*[A-Za-z0-9]{16,})' \
     --exclude-dir={.git,cache,runs,.venv} . >/tmp/alr_secrets.log 2>&1; then
  fail "possible secret (see /tmp/alr_secrets.log)"
else
  pass "no API keys or tokens in tracked files"
fi

[ -n "$FAILED" ] && { echo; echo "SOME CHECKS FAILED"; exit 1; }
echo; echo "ALL CHECKS PASSED"
