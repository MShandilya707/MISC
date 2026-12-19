# Cluster download connectivity

Prepared 19 December 2026. The new allocation can be reached over SSH, but its configured proxy at 172.16.31.200 is unreachable and a direct GitHub request fails DNS resolution. The user has now reported **PyPI HTTP 200** through the laptop proxy/reverse-forward route below. GitHub/source-host and checkpoint downloads still need their own checks.

The project was transferred as a Git bundle. Bundles created with `git bundle create FILE main` may not advertise a default HEAD. Clone with `git clone --branch main FILE DESTINATION`; for an already imported clone with an unborn master branch, use `git -C DESTINATION switch -c main --track origin/main`. This repair was reproduced and verified locally. Preserve the existing objects; no recursive removal is needed.

## Download route (PyPI test passed)

Use proxy.py 2.4.10 in a separate Windows temporary virtual environment. Run its default HTTP proxy bound to 127.0.0.1:18080. Open a second Windows terminal and create an SSH reverse forward, `-R 127.0.0.1:18080:127.0.0.1:18080`, through the allocated gateway/target. Keep both terminals open during downloads. Supply current connection details only in the user terminal; do not commit credentials or gateway access identifiers.

In the cluster setup shell, set both lowercase and uppercase HTTP/HTTPS proxy variables to `http://127.0.0.1:18080`, and include localhost/127.0.0.1/::1 in both NO_PROXY variants. This routes external HTTPS downloads through the laptop's internet/DNS while leaving local policy-client communication direct. Use the ordinary CONNECT proxy; no TLS-interception plugins or certificate-verification bypass is involved.

Test a small HEAD request to `https://pypi.org/simple/pip/` with a time limit and HTTP-status output before installing environments. If the SSH server rejects the reverse forward, preserve the error and seek an approved outbound route or explicit artifact transfer. A passing PyPI request does not establish access to every source/weight host; test the relevant GitHub and checkpoint endpoints before large operations.

These settings are scoped to the setup shell. Do not rewrite shared account startup files, system DNS or the existing conda environment. Git may also have explicit proxy configuration, so verify Git separately and apply a per-command override when needed. The laptop and SSH tunnel must remain connected while this route is in use; tmux does not preserve a disconnected forwarding connection.

## Policy installation stage

`setup_cluster_policy.sh` checks the project directory and tools, logs storage/software versions, tests PyPI and a GitHub Git endpoint, and pins OpenPI to 215abfb217dbac7d5f1273282331b9b1866c0479. This revision was inspected for the new-host setup; equality to the original host's upstream commit has not been established. It initializes the HTTPS submodules and installs the frozen lock in its own Python 3.11.16 environment. It checks that JAX 0.5.3 selects GPU and produces a correct matrix product, then writes a package freeze and setup manifest with source hashes. It does not download pi05 weights or install/test the simulator at this stage.

Transfer the committed installer file from the Windows workspace to `~/misc/setup_cluster_policy.sh` over the same working SSH route. On Linux run a Bash syntax check first, then execute it only on success. Keep the laptop proxy and reverse-forward terminals open. The installer logs under `~/misc/logs` and stops on command failure. Remote install success remains pending.

The user subsequently reported both installer success messages on 20 December. Next, transfer `smoke_cluster_policy.py` to `~/misc/` and run it with `~/misc/openpi/.venv/bin/python -I -u`. It uses anonymous gcsfs with `session_kwargs={'trust_env': True}` for the public checkpoint and tokenizer, checks source checksums and preserves completed downloads. It records three same-input/key synthetic inference calls in a new run report. Actual GCS download/model results are pending; simulator setup follows this gate.

The first attempt reached the checkpoint inventory but exposed the helper's incorrect MD5-only assumption. Use the updated download-check version 2, which supports CRC32C-only GCS objects using the already locked google-crc32c library. All available MD5/CRC32C checks and size must match; file publication and metadata-stability gates remain in place. No environment reinstall or cache removal is required.

The user subsequently confirmed model inference passed and the three same-input/key outputs agreed. Transfer `setup_cluster_libero.sh` to `~/misc/`, run `bash -n` on Linux, then execute it in the cluster tmux session with both laptop network helpers open. It installs the separate simulator environment and attempts EGL rendering of both cameras. Actual rendering and policy-client integration are still pending. Explicit OSMesa testing is available if the container lacks usable EGL, but requires its system libraries and a separately recorded result.

Primary references:

- https://pypi.org/project/proxy.py/2.4.10/
- https://github.com/abhinavsingh/proxy.py
- https://man.openbsd.org/ssh
- https://docs.astral.sh/uv/reference/environment/
