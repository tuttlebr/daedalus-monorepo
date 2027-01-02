"""An isolated HTTP fixture stands in for the Sandbox v1 pod."""

import secrets
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import connector_sandbox as receiver
from connector_receiver import Receiver, grant
from connectors import sandbox
from connectors.contract import Denied, Request, encode
from connectors.release import binding_id


class Capabilities(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.provider = root / "provider"
        self.provider.write_text(secrets.token_urlsafe(32))
        self.provider.chmod(0o440)
        self.response = {
            "isolation": "openshell",
            "networkMode": "isolated",
            "commands": ["curl", "true", "python3", "bash", "true"],
            "shell": "PRIVATE",
        }
        self.status = 200
        self.extra_length = 0
        self.calls = []
        fixture = self

        class Provider(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                fixture.calls.append((self.path, self.headers["Authorization"]))
                raw = encode(fixture.response)
                self.send_response(fixture.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw) + fixture.extra_length))
                self.end_headers()
                self.wfile.write(raw)

        server = self.enterContext(HTTPServer(("127.0.0.1", 0), Provider))
        thread = threading.Thread(
            target=server.serve_forever, args=(0.01,), daemon=True
        )
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        self.binding = dict(
            owner="alice",
            resource="catalog",
            operation=receiver.OPERATION,
            scope=dict(
                owner="alice",
                profile="commands",
                run="$run",
                conversation="$conversation",
            ),
            account="example",
            credential_version="v1",
            peer={
                "host": "receiver.example.test",
                "port": 8443,
                "address": "192.0.2.1",
            },
        )
        self.release = SimpleNamespace(
            version="test",
            current=Mock(),
            bindings={binding_id(self.binding): self.binding},
        )
        self.registry = root / "registry"
        self.token, registry = grant(self.release, self.binding, int(time.time()) + 60)
        self.registry.write_bytes(encode(registry))
        self.upstream = receiver.Sandbox("127.0.0.1", server.server_port, self.provider)
        self.receiver = Receiver(
            self.release, self.registry, (receiver.OPERATION,), self.upstream
        )

    def send(self, method="GET", path=receiver.PATH, body=None):
        return self.receiver.request(
            self.token, method, path, body, "receiver.example.test:8443"
        )

    def test_discovery_returns_allowlisted_commands_without_credentials(self):
        req = Request(
            "alice",
            "run-1",
            "chat",
            "",
            "",
            "interactive",
            receiver.OPERATION,
            "catalog",
            {},
        )
        scope = dict(self.binding["scope"], run=req.run, conversation=req.conversation)
        result = sandbox.execute(req, scope, self.send)
        self.assertEqual(result, {"commands": ["python3", "true"]})
        self.assertEqual(
            self.calls, [(receiver.PATH, "Bearer " + self.provider.read_text())]
        )
        self.assertNotIn(self.token, repr(self.calls))
        replacement = self.provider.with_name("rotated")
        replacement.write_text(secrets.token_urlsafe(32))
        replacement.chmod(0o440)
        replacement.replace(self.provider)
        self.assertEqual(
            self.send(),
            {
                k: v
                for k, v in self.response.items()
                if k in ("isolation", "networkMode")
            }
            | result,
        )
        self.assertNotEqual(self.calls[0], self.calls[1])

    def test_credential_cannot_execute_or_inject_arguments(self):
        for request in (
            dict(method="POST"),
            dict(path="/v1/execute"),
            dict(path="/v1/commands"),
            dict(path="/v1/capabilities?scope=all"),
            dict(body={}),
        ):
            with self.subTest(request=request), self.assertRaises(Denied):
                self.send(**request)
        self.assertFalse(self.calls)

    def test_release_or_token_revocation_prevents_upstream_dispatch(self):
        self.release.current.side_effect = [None, None, None, Denied()]
        with self.assertRaises(Denied):
            self.send()
        self.release.current.side_effect = None
        self.registry.write_bytes(encode({}))
        with self.assertRaises((Denied, KeyError)):
            self.send()
        self.assertFalse(self.calls)

    def test_invalid_network_or_broad_file_stops_before_request(self):
        for address in (
            "metadata.example",
            "169.254.169.254",
            "1.1.1.1",
            "::ffff:127.0.0.1",
            "0.0.0.0",
        ):
            with self.assertRaises((Denied, ValueError)):
                receiver.Sandbox(address, 8080, self.provider)
        self.provider.chmod(0o644)
        with self.assertRaises(Denied):
            self.send()
        self.assertFalse(self.calls)

    def test_refuses_bad_or_broad_catalogs(self):
        original = self.response
        for mismatch in (
            {"networkMode": "host"},
            {"isolation": "bubblewrap"},
            {"commands": "python3"},
            {"commands": [True]},
            {"echo": self.provider.read_text()},
        ):
            self.response = {**original, **mismatch}
            with self.assertRaises(Denied):
                self.send()

    def test_redirects_and_incomplete_bodies_are_not_retried(self):
        self.status = 302
        with self.assertRaises(Denied):
            self.send()
        self.status = 200
        self.extra_length = 1
        with self.assertRaises(Denied):
            self.send()
        self.assertEqual(len(self.calls), 2)
