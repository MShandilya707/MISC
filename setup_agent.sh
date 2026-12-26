#!/usr/bin/env bash
# Separate environment for the vision-language agent, and the model download.
# Needs the laptop proxy and reverse tunnel. Safe to run again: downloads resume.
set -euo pipefail

root="$HOME/misc"
venv="$root/vlm/.venv"
model="Qwen/Qwen3.8-27B"

export http_proxy=http://127.0.0.1:18080
export https_proxy="$http_proxy" HTTP_PROXY="$http_proxy" HTTPS_PROXY="$http_proxy"
export no_proxy="localhost,127.0.0.1,::1" NO_PROXY="localhost,127.0.0.1,::1"
export UV_CACHE_DIR="$root/cache/uv" UV_PYTHON_INSTALL_DIR="$root/uv-python"
export HF_HOME="$root/cache/hf" HF_HUB_DISABLE_XET=1
unset PYTHONPATH LD_LIBRARY_PATH
# A SOCKS setting from the login shell overrides the HTTP proxy and breaks the download.
unset ALL_PROXY all_proxy

mkdir -p "$root/vlm" "$HF_HOME"

free_gb=$(df -BG --output=avail "$root/" | tail -1 | tr -dc '0-9')
echo "Free space: ${free_gb} GB"
if [ ! -d "$HF_HOME/hub/models--Qwen--Qwen3.8-27B" ] && [ "$free_gb" -lt 80 ]; then
    echo "STOP: need about 80 GB free for the model and environment." >&2
    exit 1
fi

curl --head --fail --silent --show-error --max-time 30 --output /dev/null \
    --write-out 'Hugging Face HTTP %{http_code}\n' "https://huggingface.co/$model"

[ -x "$venv/bin/python" ] || uv venv --python 3.11 "$venv"
uv pip install --python "$venv/bin/python" --upgrade torch torchvision transformers accelerate pillow numpy huggingface_hub
uv pip freeze --python "$venv/bin/python" > "$root/vlm/freeze.txt"

# Few parallel files and a long timeout: the link through the laptop is slow.
export HF_HUB_DOWNLOAD_TIMEOUT=120
until "$venv/bin/hf" download "$model" --max-workers 2; do
    echo "Download interrupted; retrying in 30 seconds (Ctrl+C to stop)."
    sleep 30
done

"$venv/bin/python" - <<'PY'
import torch, transformers
from transformers import AutoConfig
assert torch.cuda.is_available(), "torch cannot see the GPU"
AutoConfig.from_pretrained("Qwen/Qwen3.8-27B", local_files_only=True)
print("torch", torch.__version__, "transformers", transformers.__version__, torch.cuda.get_device_name(0))
print("AGENT ENVIRONMENT READY")
PY
