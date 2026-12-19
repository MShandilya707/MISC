#!/usr/bin/env bash
# Install the isolated policy environment on the newly allocated Linux host.
# Requires the laptop HTTP proxy/SSH reverse forward already tested by curl.
set -euo pipefail

if [[ "${1:-}" == "--help" ]]; then
    printf 'Usage: bash setup_cluster_policy.sh\nRequires ~/misc/code, uv, git, and the download tunnel on 127.0.0.1:18080.\n'
    exit 0
fi
if (( $# != 0 )); then
    printf 'Unexpected arguments; use --help.\n' >&2
    exit 2
fi
if [[ ! -d "$HOME/misc/code/.git" ]]; then
    printf 'Expected the existing project checkout at ~/misc/code.\n' >&2
    exit 1
fi
for misc_tool in git uv python3 curl timeout tee sha256sum realpath; do
    command -v "$misc_tool" >/dev/null || { printf 'Missing tool: %s\n' "$misc_tool" >&2; exit 1; }
done

misc_script="$(realpath "${BASH_SOURCE[0]}")"
misc_root="$(realpath "$HOME/misc")"
misc_stamp="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$misc_root/logs" "$misc_root/cache/uv" "$misc_root/cache/openpi" "$misc_root/python"
misc_log="$misc_root/logs/cluster_policy_setup_${misc_stamp}.log"
exec > >(tee "$misc_log") 2>&1
printf 'Setup log: %s\nWorkspace: %s\n' "$misc_log" "$misc_root"
df -h "$misc_root"
uv --version
git --version

# Scope all settings to this script and its children, not shared startup files.
export http_proxy=http://127.0.0.1:18080
export https_proxy="$http_proxy" HTTP_PROXY="$http_proxy" HTTPS_PROXY="$http_proxy"
export all_proxy="$http_proxy" ALL_PROXY="$http_proxy"
export no_proxy=localhost,127.0.0.1,::1 NO_PROXY=localhost,127.0.0.1,::1
# Also override explicit Git proxy settings for spawned Git/submodule requests.
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=http.proxy GIT_CONFIG_VALUE_0="$http_proxy"
export GIT_CONFIG_KEY_1=http.https://github.com/.proxy GIT_CONFIG_VALUE_1="$http_proxy"
export GIT_LFS_SKIP_SMUDGE=1
export UV_CACHE_DIR="$misc_root/cache/uv"
export UV_PYTHON_INSTALL_DIR="$misc_root/python"
export UV_LINK_MODE=copy
export UV_HTTP_TIMEOUT=300
export OPENPI_DATA_HOME="$misc_root/cache/openpi"
export XLA_PYTHON_CLIENT_PREALLOCATE=false

curl --head --fail --silent --show-error --connect-timeout 10 --max-time 30 \
    --output /dev/null --write-out 'PyPI HTTP %{http_code}\n' https://pypi.org/simple/pip/
timeout 60s git ls-remote https://github.com/Physical-Intelligence/openpi.git HEAD

# Pin the revision inspected for this new-host setup; historical host parity is
# a separate check. Preserve any existing upstream working-tree edits.
misc_revision=215abfb217dbac7d5f1273282331b9b1866c0479
misc_openpi="$misc_root/openpi"
if [[ ! -e "$misc_openpi" ]]; then
    git clone https://github.com/Physical-Intelligence/openpi.git "$misc_openpi"
fi
if [[ ! -d "$misc_openpi/.git" ]]; then
    printf 'Existing openpi path is not a Git checkout; inspect it before proceeding.\n' >&2
    exit 1
fi
if [[ -n "$(git -C "$misc_openpi" status --porcelain)" ]]; then
    printf 'Existing openpi checkout has edits; preserve/review them before proceeding.\n' >&2
    exit 1
fi
git -C "$misc_openpi" checkout --detach "$misc_revision"
git -C "$misc_openpi" submodule update --init --recursive
cd "$misc_openpi"

uv python install 3.11.16
uv sync --frozen --no-dev --python 3.11.16
uv pip install --python .venv/bin/python --no-deps -e .

.venv/bin/python -I -u - <<'PY'
import sys
import jax
import jax.numpy as jnp

print('Python:', sys.version)
print('JAX:', jax.__version__)
print('Backend:', jax.default_backend())
print('Devices:', jax.devices())
assert jax.__version__ == '0.5.3', 'Unexpected JAX version'
assert jax.default_backend() == 'gpu', 'JAX is not using the GPU'
x = jnp.ones((512, 512), dtype=jnp.float32)
y = (x @ x).block_until_ready()
assert float(y[0, 0]) == 512.0
print('JAX GPU COMPUTATION PASSED')
PY

uv pip freeze --python .venv/bin/python > "$misc_root/environment-cluster-policy.txt"
python3 - "$misc_root" "$misc_stamp" "$misc_script" "$misc_log" "$misc_revision" <<'PY'
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

root, stamp, script, log, revision = sys.argv[1:]
root = Path(root)
record = {
    'setup_stage': 'policy_environment', 'host': platform.node(),
    'workspace': str(root), 'openpi_commit': revision,
    'project_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=str(root / 'code'), text=True).strip(),
    'installer_sha256': hashlib.sha256(Path(script).resolve().read_bytes()).hexdigest(),
    'upstream_lock_sha256': hashlib.sha256((root / 'openpi/uv.lock').read_bytes()).hexdigest(),
    'package_freeze_sha256': hashlib.sha256((root / 'environment-cluster-policy.txt').read_bytes()).hexdigest(),
    'log': log, 'jax_gpu_computation_passed': True,
    'not_yet_tested': ['pi05 model inference', 'LIBERO rendering', 'replay and policy repeatability', 'cross-host equivalence'],
}
path = root / 'logs' / ('cluster_policy_setup_' + stamp + '.json')
path.write_text(json.dumps(record, indent=2) + '\n')
print('Setup manifest:', path)
PY
printf 'POLICY ENVIRONMENT READY. Model inference and simulator checks are next.\n'
