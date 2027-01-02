"""Serve just the signed S1 command catalog to the authority over HTTPS.

Mount the Sandbox credential read-only at /provider/credential (0400 or
0440). Prefer a sidecar with the default loopback upstream. A separate
receiver requires a private, protected network path and egress restricted
to the reviewed numeric Sandbox Service and port. The existing v1 API
uses HTTP on this hop. Never give its execution credential to a caller.
"""

import argparse
import http.client
import ipaddress
import os
import re
import stat
import sys
from pathlib import Path

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
if HERE in (Path("/srv/scripts"), Path("/opt/scripts")):
    sys.path.insert(1, "/srv")

from connector_receiver import configure, start
from connectors.contract import decode, require
from connectors.transport import _reject_echo

OPERATION = "sandbox.capabilities"
PATH = "/v1/capabilities"
COMMANDS = ("python3", "check-rust", "lint-rust", "check-python-format", "true")
NETWORKS = tuple(
    map(
        ipaddress.ip_network,
        ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"),
    )
)


class Sandbox:
    def __init__(self, address, port, provider):
        ip = ipaddress.ip_address(address)
        require(str(ip) == address and "%" not in address)
        require(address in ("127.0.0.1", "::1") or any(ip in net for net in NETWORKS))
        require(type(port) is int and 0 < port <= 65535)
        self.address, self.port, self.provider = address, port, provider

    def __call__(self, binding, method, path, body, recheck):
        require(binding["operation"] == OPERATION and method == "GET")
        require(path == PATH and body is None)
        scope = binding["scope"]
        require(scope["profile"] == "commands" and scope["owner"] == binding["owner"])
        recheck()
        with self.provider.open("rb") as file:
            info = os.fstat(file.fileno())
            require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o027)
            require(info.st_size <= 8194)
            key = file.read(8195).decode("ascii").strip()
            require(re.fullmatch(r"[!-~]{12,8192}", key))

        # No inbound header, path, client credential or query is forwarded.
        conn = http.client.HTTPConnection(self.address, self.port, timeout=5)
        try:
            recheck()
            conn.connect()
            require(conn.sock.getpeername()[:2] == (self.address, self.port))
            recheck()
            conn.request("GET", PATH, headers={"Authorization": "Bearer " + key})
            response = conn.getresponse()
            require(response.status == 200)
            headers = response.headers
            require(headers.get_all("Content-Type") == ["application/json"])
            require(
                "Transfer-Encoding" not in headers and "Content-Encoding" not in headers
            )
            (length,) = headers.get_all("Content-Length")
            require(re.fullmatch("[1-9][0-9]{0,5}", length) and int(length) <= 131072)
            raw = response.read(int(length))
            require(len(raw) == int(length))
        finally:
            conn.close()

        data = decode(raw)
        _reject_echo(data, key)
        require(data["isolation"] == "openshell" and data["networkMode"] == "isolated")
        commands = data["commands"]
        require(type(commands) is list and all(type(c) is str for c in commands))
        return {
            "isolation": "openshell",
            "networkMode": "isolated",
            "commands": [c for c in COMMANDS if c in commands],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    configure(parser)
    parser.add_argument("--sandbox-address", default="127.0.0.1")
    parser.add_argument("--sandbox-port", type=int, required=True)
    parser.add_argument("--provider", type=Path, default=Path("/provider/credential"))
    args = parser.parse_args()
    handler = Sandbox(args.sandbox_address, args.sandbox_port, args.provider)
    start(args, (OPERATION,), handler)


if __name__ == "__main__":
    main()
