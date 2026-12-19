# Cluster download connectivity

Prepared 19 December 2026. The new allocation can be reached over SSH, but its configured proxy at 172.16.31.200 is unreachable and a direct GitHub request fails DNS resolution. No successful package-index request has yet been reported.

The project was transferred as a Git bundle. Bundles created with `git bundle create FILE main` may not advertise a default HEAD. Clone with `git clone --branch main FILE DESTINATION`; for an already imported clone with an unborn master branch, use `git -C DESTINATION switch -c main --track origin/main`. This repair was reproduced and verified locally. Preserve the existing objects; no recursive removal is needed.

## Proposed download route (pending cluster test)

Use proxy.py 2.4.10 in a separate Windows temporary virtual environment. Run its default HTTP proxy bound to 127.0.0.1:18080. Open a second Windows terminal and create an SSH reverse forward, `-R 127.0.0.1:18080:127.0.0.1:18080`, through the allocated gateway/target. Keep both terminals open during downloads. Supply current connection details only in the user terminal; do not commit credentials or gateway access identifiers.

In the cluster setup shell, set both lowercase and uppercase HTTP/HTTPS proxy variables to `http://127.0.0.1:18080`, and include localhost/127.0.0.1/::1 in both NO_PROXY variants. This routes external HTTPS downloads through the laptop's internet/DNS while leaving local policy-client communication direct. Use the ordinary CONNECT proxy; no TLS-interception plugins or certificate-verification bypass is involved.

Test a small HTTPS request to `https://pypi.org/simple/` with a time limit and HTTP-status output before installing environments. If the SSH server rejects the reverse forward, preserve the error and seek an approved outbound route or explicit artifact transfer. A passing PyPI request does not establish access to every source/weight host; test the relevant GitHub and checkpoint endpoints before large operations.

These settings are scoped to the setup shell. Do not rewrite shared account startup files, system DNS or the existing conda environment. Git may also have explicit proxy configuration, so verify Git separately and apply a per-command override when needed. The laptop and SSH tunnel must remain connected while this route is in use; tmux does not preserve a disconnected forwarding connection.

Primary references:

- https://pypi.org/project/proxy.py/2.4.10/
- https://github.com/abhinavsingh/proxy.py
- https://man.openbsd.org/ssh
- https://docs.astral.sh/uv/reference/environment/
