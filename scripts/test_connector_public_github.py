"""Offline G1 receiver and operator discovery contract."""

import tempfile
import time
import unittest
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import connector_public_github as gh
import connector_receiver as ingress
from connectors import infrastructure
from connectors.contract import Denied, Request, encode
from connectors.release import binding_id

ADDRESS = "1.1.1.1"
REPO = "alice/project"
BASE = "a" * 40


def response(data, status=200):
    raw = encode(data)
    headers = Message()
    headers["Content-Type"] = "application/json; charset=utf-8"
    headers["Content-Length"] = str(len(raw))
    return SimpleNamespace(status=status, headers=headers, read=lambda n: raw[:n])


class PublicRead(unittest.TestCase):
    def setUp(self):
        self.connection = self.enterContext(patch.object(gh, "PinnedConnection"))
        self.client = self.connection.return_value
        self.repo = {
            "node_id": "R_123",
            "id": 79,
            "private": False,
            "visibility": "public",
            "full_name": REPO,
            "description": "PRIVATE",
        }
        self.commit = {
            "sha": BASE,
            "stats": {"additions": 6, "deletions": 2},
            "message": "PRIVATE",
        }
        self.client.getresponse.side_effect = [
            response(self.repo),
            response(self.commit),
        ]
        self.req = Request(
            "alice",
            "run-1",
            "chat",
            "",
            "",
            "interactive",
            gh.OPERATION,
            gh.RESOURCE,
            {"base": BASE},
        )
        scope = {"owner": "alice", "repository_id": "R_123", "base": BASE}
        self.binding = dict(
            owner="alice",
            account="github-public:79",
            operation=gh.OPERATION,
            resource=gh.RESOURCE,
            scope=scope,
            credential_version="v1",
            peer={
                "host": "receiver.example.test",
                "port": 8443,
                "address": "192.0.2.1",
            },
        )
        release = SimpleNamespace(
            version="synthetic",
            current=Mock(),
            bindings={binding_id(self.binding): self.binding},
        )
        self.token, registry = ingress.grant(
            release, self.binding, int(time.time()) + 30
        )
        self.file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "registry"
        self.file.write_bytes(encode(registry))
        self.receiver = ingress.Receiver(
            release, self.file, (gh.OPERATION,), gh.PublicGitHub(ADDRESS, REPO)
        )
        self.body = {
            "query": infrastructure._COMMIT,
            "variables": {"base": BASE, "repo": "R_123"},
        }

    def send(self, method="POST", path="/graphql", body=None):
        return self.receiver.request(
            self.token,
            method,
            path,
            self.body if body is None else body,
            "receiver.example.test:8443",
        )

    def test_signed_adapter_returns_only_counts_and_sha(self):
        result = infrastructure.execute(self.req, self.binding["scope"], self.send)
        self.assertEqual(result, {"oid": BASE, "additions": 6, "deletions": 2})
        self.assertEqual(self.connection.call_count, 2)
        for connection in self.connection.call_args_list:
            self.assertEqual(
                connection.args,
                (dict(host="api.github.com", address=ADDRESS, port=443),),
            )
        self.assertEqual(
            [call.args for call in self.client.request.call_args_list],
            [("GET", "/repos/" + REPO), ("GET", "/repos/" + REPO + "/commits/" + BASE)],
        )
        for call in self.client.request.call_args_list:
            headers = call.kwargs["headers"]
            self.assertTrue(headers["User-Agent"])
            self.assertNotIn("Authorization", headers)
            self.assertNotIn(self.token, repr(call))
        self.assertEqual(self.client.close.call_count, 2)

    def test_discovery_uses_the_same_public_identity_and_stats_checks(self):
        self.assertEqual(gh.discover(ADDRESS, REPO, BASE), (79, "R_123", 6, 2))

    def test_no_alternate_path_query_or_variables(self):
        for request in (
            dict(path="/graphql?query=other"),
            dict(method="GET"),
            dict(body={**self.body, "query": "mutation Something"}),
            dict(body={**self.body, "extra": True}),
            dict(body={**self.body, "variables": {"base": "b" * 40, "repo": "R_123"}}),
            dict(body={**self.body, "variables": {"base": BASE, "repo": "R_OTHER"}}),
        ):
            with self.subTest(request=request), self.assertRaises(Denied):
                self.send(**request)
        self.connection.assert_not_called()

    def test_rejects_non_public_peers_and_untrusted_repository_parts(self):
        for ip, repo, sha in (
            ("127.0.0.1", REPO, BASE),
            ("10.1.0.1", REPO, BASE),
            (ADDRESS, "../project", BASE),
            (ADDRESS, "alice/..", BASE),
            (ADDRESS, "alice/project?token=x", BASE),
            (ADDRESS, REPO, "main"),
        ):
            with self.assertRaises(Denied):
                gh.discover(ip, repo, sha)
        self.connection.assert_not_called()

    def test_repository_must_match_before_commit_is_read(self):
        for mismatch in (
            {"node_id": "R_other"},
            {"id": 80},
            {"private": True},
            {"private": 0},
            {"visibility": "internal"},
            {"full_name": "bob/project"},
        ):
            self.client.reset_mock()
            self.client.getresponse.side_effect = [response({**self.repo, **mismatch})]
            with self.subTest(mismatch=mismatch), self.assertRaises(Denied):
                self.send()
            self.client.request.assert_called_once()

    def test_changed_commit_or_invalid_statistics(self):
        for mismatch in (
            {"sha": "b" * 40},
            {"stats": {"additions": True, "deletions": 0}},
            {"stats": {"additions": 0, "deletions": -1}},
        ):
            self.client.getresponse.side_effect = [
                response(self.repo),
                response({**self.commit, **mismatch}),
            ]
            with self.assertRaises(Denied):
                self.send()

    def test_upstream_redirect_and_bad_json_framing_are_not_followed(self):
        truncated = response(self.repo)
        truncated.headers.replace_header("Content-Length", "99999")
        for reply in (response({}, 301), response({}, 429), truncated):
            self.client.reset_mock()
            self.client.getresponse.side_effect = [reply]
            with self.assertRaises(Denied):
                self.send()
            self.client.request.assert_called_once()
            self.client.close.assert_called_once()

    def test_revocation_between_requests_prevents_second_get(self):
        def revoke():
            self.file.write_bytes(encode({}))
            return response(self.repo)

        self.client.getresponse.side_effect = revoke
        with self.assertRaises((Denied, KeyError)):
            self.send()
        self.client.request.assert_called_once()
