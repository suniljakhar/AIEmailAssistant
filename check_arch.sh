#!/bin/bash
errors=0
P="✅ Clean"
F="❌ VIOLATION"

run_check() {
  local label="$1"; shift
  local result
  result=$(grep -rn "$@" 2>/dev/null || true)
  if [ -z "$result" ]; then
    echo "$P  $label"
  else
    echo "$F  $label"
    echo "$result"
    errors=$((errors + 1))
  fi
}

echo ""
echo "═══ Dependency Rule Checks ═══"

run_check "domain/ has zero project imports" \
  -e "from src\." -- src/domain/

run_check "use_cases/ imports domain/ only (no infra/interface/config)" \
  -e "from src\.infrastructure" -e "from src\.interface" -e "from src\.config" \
  -- src/use_cases/

run_check "infrastructure/ does not import interface/" \
  -e "from src\.interface" -- src/infrastructure/

echo ""
echo "═══ Composition Root Check ═══"

concrete_outside_root=$(
  grep -rn \
    "OpenAIProvider\|LMStudioProvider\|JsonProfileRepository" \
    src/ --include="*.py" 2>/dev/null \
  | grep -v "graph\.py\|__init__\|test_\|conftest" || true
)
if [ -z "$concrete_outside_root" ]; then
  echo "$P  Concrete classes only in graph.py"
else
  echo "$F  Concrete classes found outside composition root:"
  echo "$concrete_outside_root"
  errors=$((errors + 1))
fi

echo ""
if [ "$errors" -eq 0 ]; then
  echo "✅  All architecture checks passed."
else
  echo "❌  $errors violation(s) found. Fix before proceeding to Phase 12."
  exit 1
fi
