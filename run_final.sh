#!/usr/bin/env bash
# Final test on starting positions 30-37. Rules: FINAL_TEST.md. Safe to run again.
set -eo pipefail
cd "$HOME/misc"
mkdir -p logs
exec > >(tee -a logs/final.log) 2>&1
sha256sum runs/live_model.npz
OUTPUT=runs/final_test bash code/run_live_combined.sh $(seq 30 37)
sha256sum runs/live_model_combined.npz
openpi/examples/libero/.venv/bin/python code/live_detect.py compare runs/final_test runs/live_model.npz
echo FINAL DONE
