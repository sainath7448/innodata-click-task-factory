#!/bin/bash
# Oracle solution for "Configuration-file defaults (TOML/YAML/JSON) merged below CLI and env": apply the reference patch to the repo in /app.
set -euo pipefail

cd /app
SOLUTION_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
git apply --verbose "$SOLUTION_DIR/solution.diff"
echo "Applied reference solution for config_file_defaults."
