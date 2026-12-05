#!/bin/bash
# Oracle solution for "click.spinner that cooperates with click.echo": apply the reference patch to the repo in /app.
set -euo pipefail

cd /app
SOLUTION_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
git apply --verbose "$SOLUTION_DIR/solution.diff"
echo "Applied reference solution for echo_aware_spinner."
