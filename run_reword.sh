#!/usr/bin/env bash
# Retry with the original or an updated instruction. Rules: INSTRUCTION_TEST.md.
# Usage: bash run_reword.sh [starting positions...]   (default: 28 to 37)
# Safe to run again: finished runs are skipped.
set -eo pipefail
unset ALL_PROXY all_proxy HTTP_PROXY HTTPS_PROXY http_proxy https_proxy

root="$HOME/misc"
cd "$root"
mkdir -p logs
exec > >(tee -a logs/reword.log) 2>&1
[ -f runs/live_model.npz ] || { echo "STOP: runs/live_model.npz is not on the server"; exit 1; }
inits=("${@:-}")
[ -n "${inits[0]}" ] || inits=(28 29 30 31 32 33 34 35 36 37)

listening() { (exec 3<>/dev/tcp/127.0.0.1/18765) 2>/dev/null; }
if ! listening; then
    echo "starting the policy server"
    (cd openpi && XLA_PYTHON_CLIENT_PREALLOCATE=false OPENPI_DATA_HOME="$root/cache/openpi" \
        exec .venv/bin/python "$root/code/serve_seeded_policy.py") > logs/reword_server.log 2>&1 &
    server=$!
    trap 'kill "$server" 2>/dev/null || true' EXIT   # only the server this script started
    for _ in $(seq 120); do
        listening && break
        kill -0 "$server" 2>/dev/null || { echo "STOP: policy server failed"; tail -n 20 logs/reword_server.log; exit 1; }
        sleep 5
    done
    listening || { echo "STOP: policy server did not start in 10 minutes"; exit 1; }
fi

source egl.env
export LIBERO_CONFIG_PATH="$root/libero-config" MPLBACKEND=Agg
openpi/examples/libero/.venv/bin/python -u code/reword_on_alarm.py --inits "${inits[@]}" \
    --monitor runs/live_model.npz --output runs/reword_dev 2>&1 |
    grep --line-buffered -E "task=|SUMMARY|Error|STOP"
echo "REWORD DONE"
