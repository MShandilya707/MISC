#!/usr/bin/env bash
# Live test of the detector that uses readings and policy features.
# Usage: bash run_live_combined.sh [starting positions...]   (default: 28 29)
set -eo pipefail
unset ALL_PROXY all_proxy HTTP_PROXY HTTPS_PROXY http_proxy https_proxy

root="$HOME/misc"
cd "$root"
mkdir -p logs
exec > >(tee -a logs/live_combined.log) 2>&1
inits=("${@:-}")
[ -n "${inits[0]}" ] || inits=(28 29)
model=runs/live_model_combined.npz

if [ ! -f "$model" ]; then
    echo "training the combined detector"
    openpi/.venv/bin/python -u code/live_detect.py train runs/detect_packed.npz \
        --features runs/policy_features.npz --output "$model"
fi

# Its own port, so a server without features is never reused by mistake.
port=18766
listening() { (exec 3<>/dev/tcp/127.0.0.1/$port) 2>/dev/null; }
if listening; then echo "STOP: something is already using port $port"; exit 1; fi
echo "starting the policy server with features"
(cd openpi && XLA_PYTHON_CLIENT_PREALLOCATE=false OPENPI_DATA_HOME="$root/cache/openpi" \
    exec .venv/bin/python "$root/code/serve_seeded_policy.py" --features --port $port) \
    > logs/live_combined_server.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for _ in $(seq 120); do
    listening && break
    kill -0 "$server" 2>/dev/null || { echo "STOP: policy server failed"; tail -n 20 logs/live_combined_server.log; exit 1; }
    sleep 5
done
listening || { echo "STOP: policy server did not start in 10 minutes"; exit 1; }

source egl.env
export LIBERO_CONFIG_PATH="$root/libero-config" MPLBACKEND=Agg
python=openpi/examples/libero/.venv/bin/python
"$python" code/collect_detection.py --drop-duration 80 --goal-distance 0.15 --goal-delay 40 \
    --inits "${inits[@]}" --port $port --monitor "$model" --output "${OUTPUT:-runs/live_combined}" 2>&1 |
    grep --line-buffered -E "task=|ALARM|SUMMARY|Error"
"$python" code/live_detect.py report "${OUTPUT:-runs/live_combined}"
echo "LIVE DONE"
