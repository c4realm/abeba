#!/usr/bin/env bash
# One command to run every quality and security gate. Agents must run this before each commit.
set -u
cd "$(dirname "$0")/.."
fail=0
step() { local name="$1"; shift; echo; echo "== $name"; "$@" || { echo "FAILED: $name"; fail=1; }; }

if [ -z "${VIRTUAL_ENV:-}" ]; then
  if [ -d "backend/.venv/bin" ]; then
    export PATH="$PWD/backend/.venv/bin:$PATH"
  elif [ -d "backend/.venv/Scripts" ]; then
    export PATH="$PWD/backend/.venv/Scripts:$PATH"
  fi
fi

PYTHON_BIN=""
if command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
fi

for tool in ruff bandit pip-audit; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "FAILED: missing required backend tool '$tool'. Install with: pip install -r backend/requirements-dev.txt"
    exit 1
  fi
done
if [ -z "$PYTHON_BIN" ] || ! "$PYTHON_BIN" -c "import pytest_cov" >/dev/null 2>&1; then
  echo "FAILED: pytest-cov is not importable. Install with: pip install -r backend/requirements-dev.txt"
  exit 1
fi

( cd backend
  step "ruff lint" ruff check .
  step "django check" "$PYTHON_BIN" manage.py check
  step "migrations check" "$PYTHON_BIN" manage.py makemigrations --check --dry-run
  step "backend tests + coverage" "$PYTHON_BIN" -m pytest -q --cov --cov-config=.coveragerc
  step "bandit (security lint)" bandit -q -r apps services config -ll
  step "pip-audit (dependencies)" pip-audit -r requirements.txt --progress-spinner off
  exit $fail ) || fail=1

if command -v gitleaks >/dev/null 2>&1; then
  step "gitleaks (secrets)" gitleaks detect --no-banner --redact
else
  echo; echo "== gitleaks not installed: install it (https://github.com/gitleaks/gitleaks) to scan for secrets"
fi

if [ -f frontend/package.json ]; then
  if [ ! -d frontend/node_modules ]; then
    echo
    echo "FAILED: frontend/node_modules missing - run npm ci in frontend/"
    fail=1
  else
    ( cd frontend
      step "eslint" npm run lint
      step "prettier" npm run format:check
      step "frontend tests" npm test
      step "frontend build" npm run build
      step "npm audit" npm audit --audit-level=high
      exit $fail ) || fail=1
  fi
fi

echo; [ $fail -eq 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit $fail
