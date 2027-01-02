"""Offline signed releases, local TLS, and synthetic knowledge service responses."""

import http.client
import socket
import ssl
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import connector_g1_tls as tls
import connector_knowledge as api
from connector_receiver import Receiver, Server, grant
from connector_tests.test_authority import binding
from connector_tests.test_release import fixture
from connectors import knowledge
from connectors.contract import Denied, Request, decode, encode
from connectors.release import Release, inventory, sha


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.registry = self.root / "registry.json"
        self.expires = int(time.time()) + 60
        self.bank = knowledge._bank("alice")
        self.c1 = binding(api.CONTEXT, {"owner": "alice", "collection": "kubernetes"})
        self.h1 = binding(
            api.MEMORY, {"owner": "alice", "enabled": True, "bank_exists": True}
        )
        self.h1["account"] = self.bank
        self.original, self.sign = fixture(self.root)
        self.release = self.issue(self.c1, self.h1)
        self.provider = Mock()

    def issue(self, *bindings):
        design = (self.root / "service-connections.md").read_bytes()
        builds = decode((self.root / "builds.json").read_bytes())
        raw = encode(inventory(design, list(bindings), builds))
        (self.root / "bindings.json").write_bytes(encode(list(bindings)))
        (self.root / "inventory.json").write_bytes(raw)
        self.original["bundle_sha256"] = sha(raw)
        self.sign()
        return Release(self.root, self.root / "trust")

    def register(self, target):
        token, registry = grant(self.release, target, self.expires)
        self.registry.write_bytes(encode(registry))
        receiver = Receiver(
            self.release,
            self.registry,
            (target["operation"],),
            api.Knowledge(self.provider),
        )
        return receiver, token

    def request(self, target):
        return Request(
            "alice",
            "run",
            "conversation",
            "",
            "",
            "interactive",
            target["operation"],
            target["resource"],
            {"query": "What changed?"},
        )

    def wire(self, target):
        request = self.request(target)
        path, body = knowledge._plan(request, target["scope"])
        return "POST", path, body

    def test_exact_curated_pipeline_and_ranked_text(self):
        receiver, token = self.register(self.c1)
        self.provider.side_effect = [
            {"data": [{"embedding": [0.1] * 2048}]},
            {"code": 0, "data": [{"text": "other", "internal": 1}, {"text": "match"}]},
            {"results": [{"index": 1}, {"index": 0}]},
        ]
        result = knowledge.execute(
            self.request(self.c1),
            self.c1["scope"],
            lambda *args: receiver.request(token, *args),
        )
        self.assertEqual(result, {"results": [{"text": "match"}, {"text": "other"}]})
        embed, search, rerank = (c.args for c in self.provider.call_args_list)
        self.assertEqual(embed[2], "/v1/embeddings")
        self.assertEqual(embed[3]["messages"][0]["role"], "query")
        self.assertEqual(search[2], "/v2/vectordb/entities/search")
        self.assertEqual(search[3]["collectionName"], "kubernetes")
        self.assertEqual(search[3]["outputFields"], ["text"])
        self.assertEqual(rerank[2], "/rerank")
        self.assertEqual(rerank[3]["documents"], ["other", "match"])

    def test_only_existing_bank_and_scoped_recall(self):
        receiver, token = self.register(self.h1)
        wire = self.wire(self.h1)
        self.provider.return_value = {"banks": [{"bank_id": "other"}]}
        with self.assertRaises(Denied):
            receiver.request(token, *wire)
        self.provider.assert_called_once()
        self.assertEqual(self.provider.call_args.args[2:4], ("/v1/default/banks", None))
        existing = {"banks": [{"bank_id": self.bank}]}
        self.provider.side_effect = [existing, {"results": [{"text": "OK", "id": 1}]}]
        self.assertEqual(receiver.request(token, *wire), {"results": [{"text": "OK"}]})
        self.assertEqual(
            self.provider.call_args.args[2],
            f"/v1/default/banks/{self.bank}/memories/recall",
        )
        self.provider.side_effect = [
            existing,
            {"results": [{"bank_id": "other", "text": "wrong"}]},
        ]
        with self.assertRaises(ValueError):
            receiver.request(token, *wire)

    def test_mismatched_scope_and_mutation_never_reach_providers(self):
        for target, edits in (
            (self.c1, [{"collection": "nvidia"}, {"limit": 10}, {"filter": ""}]),
            (self.h1, [{"bank_id": "other"}, {"trace": True}, {"max_tokens": 2000}]),
        ):
            receiver, token = self.register(target)
            _, path, body = self.wire(target)
            wrong = [
                ("GET", path, None),
                ("POST", path + "?owner=bob", body),
                ("POST", path.replace(self.bank, "other") + "/delete", body),
                ("POST", "/v1/context/ingest", body),
                *(("POST", path, {**body, **extra}) for extra in edits),
            ]
            for request in wrong:
                with self.assertRaises(Denied):
                    receiver.request(token, *request)
        self.provider.assert_not_called()

    def test_revocation_stops_pipeline_and_rechecks_final_reply(self):
        for stage in ("embed", "search"):
            receiver, token = self.register(self.c1)

            def revoke(binding, service, path, body, recheck, stage=stage):
                if service == stage:
                    self.registry.write_bytes(b"{}")
                if service == "embed":
                    return {"data": [{"embedding": [1.0] * 2048}]}
                return {"code": 0, "data": []}

            self.provider.reset_mock()
            self.provider.side_effect = revoke
            with self.assertRaises(KeyError):
                receiver.request(token, *self.wire(self.c1))
            self.assertEqual(self.provider.call_args.args[1], stage)

    def test_expired_changed_or_retargeted_registrations_fail_closed(self):
        receiver, token = self.register(self.c1)
        wire = self.wire(self.c1)
        key = sha(token.encode())
        entry = decode(self.registry.read_bytes())[key]
        _, other = grant(self.release, self.h1, self.expires)
        for override in (
            {"account": "other"},
            {"expires": 1},
            {"credential_version": "v2"},
            next(iter(other.values())),
        ):
            self.registry.write_bytes(encode({key: {**entry, **override}}))
            with self.assertRaises(Denied):
                receiver.request(token, *wire)
        self.registry.write_bytes(encode({key: entry}))
        with self.assertRaises(Denied):
            grant(self.release, self.c1, 0)
        self.original["expires"] += 1
        self.sign()
        receiver.release = Release(self.root, self.root / "trust")
        with self.assertRaises(Denied):
            receiver.request(token, *wire)
        self.provider.assert_not_called()

    def test_provider_account_ip_and_credential_isolation(self):
        key = self.root / "credential"
        args = SimpleNamespace(
            provider=key,
            operation=api.CONTEXT,
            milvus_ip="10.0.0.5",
            reranker_ip="10.0.0.6",
            embedder_ip="10.0.0.7",
        )
        key.write_text("test:synthetic-provider")
        key.chmod(0o400)
        provider = api.Provider(args)
        for ip in ("localhost", "127.0.0.1", "169.254.169.254", "8.8.8.8"):
            args.milvus_ip = ip
            with self.assertRaises(Denied):
                api.Provider(args)
        with self.assertRaises(Denied):
            api.validate_account(dict(self.c1, account="root"))
        with self.assertRaises(Denied):
            api.validate_account(dict(self.h1, account=knowledge._bank("bob")))
        with (
            patch.object(http.client, "HTTPConnection") as connect,
            patch.object(api, "_receipt"),
        ):
            connection = connect.return_value
            with self.assertRaises(Denied):
                provider(dict(self.c1, account="other"), "search", "/query", {}, Mock())
            connect.assert_not_called()
            for service, address in provider.servers.items():
                connection.sock.getpeername.return_value = address
                provider(self.c1, service, "/query", {}, Mock())
                headers = connection.request.call_args.args[3]
                self.assertEqual("Authorization" in headers, service == "search")
                self.assertEqual(connect.call_args.args, address)

    def test_https_filters_authorization_and_body_before_dispatch(self):
        receiver, token = self.register(self.h1)
        method, path, body = self.wire(self.h1)
        self.provider.side_effect = [
            {"banks": [{"bank_id": self.bank}]},
            {"results": [{"text": "Scoped"}]},
        ]
        host = "api.example.test"
        pin = tls.create(self.root, host)
        ca, _, _ = tls.load(self.root, host, pin)
        cert, key = self.root / pin / "tls.crt", self.root / pin / "tls.key"
        server = self.enterContext(Server(("127.0.0.1", 0), receiver, cert, key))
        thread = threading.Thread(
            target=server.serve_forever, args=(0.01,), daemon=True
        )
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        ctx = ssl.create_default_context(cadata=ca.decode())

        def send(headers, payload=None):
            if payload is None:
                payload = encode(body)
            conn = http.client.HTTPSConnection(
                *server.server_address, context=ctx, timeout=3
            )
            try:
                raw = socket.create_connection(server.server_address, timeout=3)
                conn.sock = ctx.wrap_socket(raw, server_hostname=host)
                conn.putrequest(method, path, skip_host=True)
                for name, value in headers:
                    conn.putheader(name, value)
                conn.putheader("Content-Length", str(len(payload)))
                conn.endheaders(payload)
                response = conn.getresponse()
                return response.status, decode(response.read())
            finally:
                conn.close()

        auth = ("Authorization", f"Bearer {token}")
        headers = [("Host", "api.example.test"), ("Content-Type", "application/json")]
        for bad in (
            [],
            [("Authorization", "Bearer invalid")],
            [auth, auth],
            [auth, ("Host", "other")],
        ):
            self.assertEqual(send(headers + bad), (403, {}))
        self.assertEqual(
            send(headers + [auth], b'{"query":"x","query":"y"}'), (403, {})
        )
        self.provider.assert_not_called()
        self.assertEqual(
            send(headers + [auth]), (200, {"results": [{"text": "Scoped"}]})
        )
