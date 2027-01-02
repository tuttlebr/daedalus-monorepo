"""HTTPS ingress shared by the isolated, read-only connector receivers."""

import re
import secrets
import ssl
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from socketserver import TCPServer

# Keep the projected ConfigMap mount point even when kubelet uses ..data links.
ROOT = Path(__file__).absolute().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "submodules/daedalus-agent")]
if ROOT == Path("/opt"):
    sys.path.insert(0, "/srv")

from connectors.contract import decode, encode, require
from connectors.release import Release, binding_id, fingerprint, sha
from connectors.transport import _reject_echo

READS = (
    "context.search_curated",
    "hindsight.recall",
    "sandbox.capabilities",
    "github.read_commit",
)
FIELDS = ("owner", "operation", "resource", "account", "credential_version")


def grant(release, binding, expires):
    """Return the bearer once and its non-secret registration for this release."""
    release.current()
    require(binding["operation"] in READS)
    require(encode(release.bindings[binding_id(binding)]) == encode(binding))
    require(type(expires) is int and time.time() < expires)
    token = f"{fingerprint([release.version, binding])}.{secrets.token_urlsafe(32)}"
    entry = {key: binding[key] for key in FIELDS}
    entry["expires"] = expires
    return token, {sha(token.encode()): entry}


class Receiver:
    def __init__(self, release, registry, operations, handle):
        require(operations and set(operations) <= set(READS))
        self.release = release
        self.registry = registry
        self.operations = tuple(operations)
        self.handle = handle

    def request(self, token, method, path, body, host=None):
        require(re.fullmatch(r"[a-f0-9]{64}\.[a-zA-Z0-9_-]{43}", token))
        digest = sha(token.encode())

        def resolve():
            self.release.current()
            entry = decode(self.registry.read_bytes())[digest]
            require(entry.keys() == {*FIELDS, "expires"})
            require(type(entry["expires"]) is int and time.time() < entry["expires"])
            require(entry["operation"] in self.operations)
            signed = self.release.bindings[binding_id(entry)]
            require(all(entry[k] == signed[k] for k in FIELDS))
            require(token.startswith(fingerprint([self.release.version, signed]) + "."))
            return signed

        binding = resolve()
        if host is not None:
            peer = binding["peer"]
            port = "" if peer["port"] == 443 else f":{peer['port']}"
            require(host == peer["host"] + port)

        def recheck():
            require(resolve() == binding)

        result = self.handle(binding, method, path, body, recheck)
        recheck()
        require(type(result) is dict)
        _reject_echo(result, token)
        return result


class Handler(BaseHTTPRequestHandler):
    # Only the reviewed transport's small JSON requests are supported. Close
    # each connection and avoid reflecting a URL, token or exception in logs.
    def log_message(self, *args):
        pass

    def send_error(self, *args, **kwargs):
        self.reply(403, b"{}")

    def reply(self, code, payload):
        self.close_connection = True
        self.send_response_only(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        try:
            require(self.raw_requestline.split()[1] == self.path.encode("ascii"))
            require("Transfer-Encoding" not in self.headers)
            (auth,) = self.headers.get_all("Authorization", [])
            (host,) = self.headers.get_all("Host", [])
            require(auth.startswith("Bearer "))
            lengths = self.headers.get_all("Content-Length", [])
            if self.command == "GET":
                require(lengths in ([], ["0"]))
                body = None
            else:
                require(self.headers.get_all("Content-Type") == ["application/json"])
                (size,) = lengths
                require(re.fullmatch(r"[1-9][0-9]{0,4}", size) and int(size) <= 16384)
                data = self.rfile.read(int(size))
                require(len(data) == int(size))
                body = decode(data)
                require(type(body) is dict)
            reply = self.server.receiver.request(
                auth[7:], self.command, self.path, body, host
            )
            payload = encode(reply)
            require(len(payload) <= 128 * 1024)
        except Exception:  # noqa: BLE001 - never reflect provider exceptions to callers
            self.send_error()
            return
        self.reply(200, payload)

    do_GET = do_POST


class Server(HTTPServer):
    # HTTPServer normally resolves its own FQDN at bind time. The receiver
    # has no DNS access and never advertises a name supplied by the host.
    server_bind = TCPServer.server_bind

    def __init__(self, address, receiver, cert, key):
        self.receiver = receiver
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_2
        self.tls.load_cert_chain(cert, key)
        super().__init__(address, Handler)

    def get_request(self):
        sock, peer = super().get_request()
        sock.settimeout(5)
        return self.tls.wrap_socket(sock, server_side=True), peer

    def handle_error(self, request, client_address):
        # A client disconnect must not print an upstream error.
        pass


def configure(parser):
    parser.add_argument("--release", type=Path, default=Path("/release"))
    parser.add_argument("--trust", type=Path, default=Path("/trust/trust.json"))
    parser.add_argument("--registry", type=Path, default=Path("/access/registry.json"))
    parser.add_argument("--cert", type=Path, default=Path("/tls/tls.crt"))
    parser.add_argument("--key", type=Path, default=Path("/tls/tls.key"))
    parser.add_argument("--port", type=int, default=8443)


def start(args, operations, handle):
    release = Release(args.release, args.trust)
    require(any(b["operation"] in operations for b in release.bindings.values()))
    receiver = Receiver(release, args.registry, operations, handle)
    with Server(("", args.port), receiver, args.cert, args.key) as server:
        server.serve_forever()
