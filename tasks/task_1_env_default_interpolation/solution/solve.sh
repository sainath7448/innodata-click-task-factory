#!/bin/bash
# Oracle solution for "Environment-variable interpolation in parameter defaults": apply the reference patch to the repo in /app.
set -euo pipefail

cd /app
SOLUTION_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
git apply --verbose "$SOLUTION_DIR/solution.diff"
echo "Applied reference solution for env_default_interpolation."
