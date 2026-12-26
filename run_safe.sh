#!/usr/bin/env bash
# SAFE comparison on the server: recompute policy features, then train and test.
# Safe to run again: both steps resume where they stopped.
set -euo pipefail
unset ALL_PROXY all_proxy HTTP_PROXY HTTPS_PROXY http_proxy https_proxy

root="$HOME/misc"
cd "$root"
mkdir -p logs
exec > >(tee -a logs/safe.log) 2>&1

packed=runs/detect_packed.npz
[ -f "$packed" ] || { echo "STOP: $packed is not on the server"; exit 1; }

# Training needs SciPy and PyTorch with a GPU; on a CPU it would take days.
python=""
for candidate in vlm/.venv/bin/python openpi/.venv/bin/python; do
    if "$candidate" -c 'import numpy, scipy, torch, sys; sys.exit(not torch.cuda.is_available())' 2>/dev/null; then
        python="$candidate"
        break
    fi
done
[ -n "$python" ] || { echo "STOP: no environment has SciPy and PyTorch with a GPU"; exit 1; }
echo "training will use $python"

# The features file is written only after every run is done, so keep it.
if [ ! -f runs/policy_features.npz ]; then
    XLA_PYTHON_CLIENT_PREALLOCATE=false OPENPI_DATA_HOME="$root/cache/openpi" \
        openpi/.venv/bin/python code/extract_policy_features.py runs/detect_main --output runs/policy_features.npz
fi
"$python" code/safe_eval.py "$packed" runs/policy_features.npz --output runs/safe_eval.json
echo "SAFE DONE"
