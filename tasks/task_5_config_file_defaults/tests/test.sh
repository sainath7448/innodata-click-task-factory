#!/bin/bash
# Verifier for "Configuration-file defaults (TOML/YAML/JSON) merged below CLI and env".
# Restores the upstream test suite at the base commit, adds the hidden feature
# tests, runs FAIL_TO_PASS + PASS_TO_PASS, and writes the Harbor reward.
set -uo pipefail

REPO=/app
TESTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR=/logs/verifier
mkdir -p "$LOG_DIR"

cd "$REPO"
# The agent must not be able to "pass" by editing upstream tests.
git checkout -q cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 -- tests
cp "$TESTS_DIR/test_feature_config_file_defaults.py" "$REPO/tests/test_feature_config_file_defaults.py"

python "$TESTS_DIR/run_tests.py" \
    --repo "$REPO" \
    --ini "$TESTS_DIR/pytest.ini" \
    --f2p "$TESTS_DIR/fail_to_pass.json" \
    --p2p "$TESTS_DIR/pass_to_pass.json" \
    --report "$LOG_DIR/report.json" 2>&1 | tee "$LOG_DIR/pytest_output.txt"
status=${PIPESTATUS[0]}

if [ "$status" -eq 0 ]; then
    echo 1 > "$LOG_DIR/reward.txt"
else
    echo 0 > "$LOG_DIR/reward.txt"
fi
echo "reward=$(cat "$LOG_DIR/reward.txt")"
exit 0
