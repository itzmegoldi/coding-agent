
#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "$BACKEND_ROOT"

COVERAGE_THRESHOLD="${COVERAGE_THRESHOLD:-50}"

echo "========================================"
echo " Agentify - Quality Checks"
echo "========================================"

# 1. Validate Poetry
echo ""
echo "[1/5] Checking Poetry configuration..."
poetry check

# 2. Python compilation
echo ""
echo "[2/5] Python compilation..."
poetry run python -m compileall -q src

# 3. Run tests with coverage
echo ""
echo "[3/5] Running tests with coverage..."

poetry run pytest src/tests \
    -v \
    --cov=src \
    --cov-report=term-missing \
    --cov-report=html \
    --cov-fail-under="$COVERAGE_THRESHOLD"

# 4. Linting
echo ""
echo "[4/5] Running Flake8..."

poetry run flake8 src \
    --count \
    --statistics \
    --show-source

# 5. Final result
echo ""
echo "[5/5] Quality checks completed."

echo "========================================"
echo " ALL QUALITY CHECKS PASSED"
echo "========================================"
echo "Coverage threshold: ${COVERAGE_THRESHOLD}%"
echo "Coverage report: htmlcov/index.html"
