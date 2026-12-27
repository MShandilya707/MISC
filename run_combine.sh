#!/usr/bin/env bash
# Readings plus policy features against readings alone (needs run_safe.sh's features).
set -euo pipefail
cd "$HOME/misc"
mkdir -p logs
openpi/.venv/bin/python -u code/combine_eval.py runs/detect_packed.npz runs/policy_features.npz \
    --output runs/combine_eval.json 2>&1 | tee logs/combine.log
