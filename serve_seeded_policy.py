#!/usr/bin/env python3
"""Local-only pi05_libero server with an explicit JAX key per request.

Uses openpi's existing websocket transport and policy, without patching either.
This is an experimental JAX-only adapter; it deliberately requires the policy's
private _rng field and records source hashes so that API changes fail visibly.
"""

import argparse
import hashlib
import inspect
import json
import logging
from pathlib import Path
import socket


PROTOCOL = "misc_seeded_jax_v1"


class SeededPolicy:
    def __init__(self, policy, key_factory):
        self.policy = policy
        self.key_factory = key_factory
        if not hasattr(policy, "_rng") or getattr(policy, "_is_pytorch_model", False):
            raise RuntimeError("This adapter requires an openpi JAX policy with _rng")

    def infer(self, request):
        inputs = dict(request)
        seed = inputs.pop("misc_policy_seed", None)
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**32:
            raise ValueError("Every request must contain a uint32 misc_policy_seed")
        self.policy._rng = self.key_factory(seed)
        result = dict(self.policy.infer(inputs))
        result["misc_policy_seed"] = seed
        result["misc_seed_protocol"] = PROTOCOL
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--checkpoint", type=Path,
                        default=Path.home() / "misc/cache/openpi/openpi-assets/checkpoints/pi05_libero")
    args = parser.parse_args()
    # Check before spending time loading model weights. Binding at serve time is
    # still authoritative; this only catches the usual occupied-port mistake.
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", args.port))
    import jax
    from openpi.training import config
    from openpi.policies import policy_config
    from openpi.serving import websocket_policy_server

    logging.basicConfig(level=logging.INFO)
    trained = policy_config.create_trained_policy(config.get_config("pi05_libero"), args.checkpoint)
    adapter = SeededPolicy(trained, jax.random.key)
    policy_path = Path(inspect.getfile(type(trained)))
    metadata = dict(trained.metadata)
    metadata.update({"misc_seed_protocol": PROTOCOL, "misc_config": "pi05_libero",
                     "misc_checkpoint": str(args.checkpoint.resolve()),
                     "misc_policy_source_sha256": hashlib.sha256(policy_path.read_bytes()).hexdigest(),
                     "misc_adapter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    print(json.dumps(metadata, default=str, indent=2), flush=True)
    print("Seeded policy ready at 127.0.0.1:{}".format(args.port), flush=True)
    websocket_policy_server.WebsocketPolicyServer(
        policy=adapter, host="127.0.0.1", port=args.port, metadata=metadata).serve_forever()


if __name__ == "__main__":
    main()
