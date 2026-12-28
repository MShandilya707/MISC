#!/usr/bin/env bash
# Ask the agent about saved runs, then score the three roles. Rules: AGENT_TEST.md.
# Needs the model from setup_agent.sh. Safe to run again: finished runs are skipped.
set -eo pipefail
unset ALL_PROXY all_proxy HTTP_PROXY HTTPS_PROXY http_proxy https_proxy

root="$HOME/misc"
cd "$root"
mkdir -p logs
exec > >(tee -a logs/agent_roles.log) 2>&1
python="$root/vlm/.venv/bin/python"
[ -x "$python" ] || { echo "STOP: run setup_agent.sh first"; exit 1; }
for f in runs/live_model.npz runs/live_new/settings.json runs/final_test/settings.json; do
    [ -f "$f" ] || { echo "STOP: $f is missing"; exit 1; }
done
export HF_HOME="$root/cache/hf" HF_HUB_OFFLINE=1

"$python" -u code/agent_roles.py ask runs/live_new runs/final_test \
    --detector runs/live_model.npz --output runs/agent_roles
"$python" code/agent_roles.py score runs/agent_roles/live_new runs/agent_roles/final_test
echo "AGENT ROLES DONE"
