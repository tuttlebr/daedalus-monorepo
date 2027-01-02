"""Exercise read-only GitHub App enrollment with a local synthetic release."""

import secrets
import tempfile
import time
import unittest
from copy import deepcopy
from datetime import UTC, datetime
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import connector_github as gh
from connector_tests.test_release import fixture
from connectors.contract import Denied, decode, encode
from connectors.release import Release, inventory, sha
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def reply(data, status=200):
    raw = encode(data)
    headers = Message()
    headers["Content-Type"] = "application/json; charset=utf-8"
    headers["Content-Length"] = str(len(raw))
    return SimpleNamespace(status=status, headers=headers, read=lambda n: raw[:n])


class AppIssuer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        bundle = root / "bundle"
        bundle.mkdir()
        self.profile = dict(
            app_id=123,
            installation_id=45,
            repository_id=89,
            owner="org",
            repository="project",
        )
        self.base = "a" * 40
        self.peer = {"host": "api.github.com", "address": "192.0.2.1", "port": 443}
        self.binding = dict(
            owner="alice",
            credential_version="v1",
            account="github:123:45:89",
            peer=self.peer,
            operation="github.read_commit",
            resource="pinned-commit",
            scope=dict(owner="alice", repository_id="R_example", base=self.base),
        )
        review, sign = fixture(bundle)
        design = (bundle / "service-connections.md").read_bytes()
        builds = decode((bundle / "builds.json").read_bytes())
        raw = encode(inventory(design, [self.binding], builds))
        (bundle / "bindings.json").write_bytes(encode([self.binding]))
        (bundle / "inventory.json").write_bytes(raw)
        review["bundle_sha256"] = sha(raw)
        sign()
        self.release = Release(bundle, bundle / "trust")
        self.deadline = review["expires"]
        self.pem = root / "private.pem"
        self.pem.write_bytes(
            self.key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        self.pem.chmod(0o600)
        self.jwt_file = root / "app.jwt"
        self.jwt_file.write_text(gh._jwt(123, self.pem, None))
        self.jwt_file.chmod(0o600)
        self.token = "ghs_" + secrets.token_urlsafe(400)
        self.identity = dict(
            id=45,
            app_id=123,
            account={"login": "org"},
            suspended_at=None,
            target_type="Organization",
        )
        self.repo = dict(id=89, node_id="R_example", full_name="org/project")
        self.mint = dict(
            permissions={"contents": "read", "metadata": "read"},
            token=self.token,
            expires_at=datetime.fromtimestamp(int(time.time()) + 3600, UTC).isoformat(),
            repository_selection="selected",
            repositories=[self.repo],
        )
        self.access = dict(total_count=1, repositories=[self.repo])
        self.node = {"id": "R_example", "object": {"oid": self.base}}
        self.graphql = {"data": {"node": self.node}}
        self.connection = self.enterContext(patch.object(gh, "PinnedConnection"))
        self.client = self.connection.return_value
        self.client.getresponse.side_effect = self.provider

    def provider(self):
        method, path, body, headers = self.client.request.call_args.args
        self.assertTrue(headers["User-Agent"])
        self.assertEqual(self.connection.call_args.args, (self.peer,))
        bearer = headers["Authorization"].removeprefix("Bearer ")
        if path.startswith("/app/installations/"):
            message, signature = bearer.encode().rsplit(b".", 1)
            self.key.public_key().verify(
                gh.base64.urlsafe_b64decode(signature + b"=="),
                message,
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
            header, claims = map(gh._claims, message.split(b"."))
            self.assertEqual(header["alg"], "RS256")
            self.assertEqual(claims["iss"], "123")
            self.assertLessEqual(claims["exp"] - claims["iat"], 600)
            if method == "GET":
                self.assertEqual(path, "/app/installations/45")
                return reply(self.identity)
            self.assertEqual(
                (method, path), ("POST", "/app/installations/45/access_tokens")
            )
            self.assertEqual(
                decode(body),
                {"repository_ids": [89], "permissions": {"contents": "read"}},
            )
            return reply(self.mint, 201)
        self.assertEqual(bearer, self.token)
        if method == "DELETE":
            self.assertEqual(path, "/installation/token")
            return reply({}, 204)
        if method == "GET":
            self.assertEqual(path, "/installation/repositories?per_page=2")
            return reply(self.access)
        self.assertEqual((method, path), ("POST", "/graphql"))
        self.assertEqual(
            decode(body),
            {
                "query": gh.IDENTITY,
                "variables": {"repo": "R_example", "base": self.base},
            },
        )
        return reply(self.graphql)

    def issue(self, **options):
        return gh.issue(
            self.release,
            self.binding,
            self.profile,
            **(options or {"private_key": self.pem}),
        )

    def test_both_operator_credentials_yield_only_read_enrollment(self):
        for options in ({"private_key": self.pem}, {"app_jwt": self.jwt_file}):
            self.client.reset_mock()
            result = self.issue(**options)
            self.assertEqual(
                result,
                dict(
                    operation="github.read_commit",
                    resource="pinned-commit",
                    credential=self.token,
                    expires=self.deadline,
                ),
            )
            self.assertEqual(self.client.request.call_count, 4)
            self.assertEqual(self.client.close.call_count, 4)

    def test_provider_expiry_caps_enrollment(self):
        future = int(time.time()) + 300
        self.mint["expires_at"] = datetime.fromtimestamp(future, UTC).isoformat()
        self.assertEqual(self.issue()["expires"], future - 60)

    def test_no_private_key_use_for_unsigned_scope_or_unmatched_ids(self):
        for changes in (
            dict(owner="other"),
            dict(operation="github.push_files"),
            dict(peer=dict(self.peer, host="other.example.test")),
            dict(scope=dict(self.binding["scope"], base="b" * 40)),
        ):
            with self.assertRaises((Denied, KeyError)):
                gh.issue(
                    self.release,
                    {**self.binding, **changes},
                    self.profile,
                    private_key=self.pem,
                )
        for changes in (
            dict(app_id=124),
            dict(installation_id=12),
            dict(repository_id=90),
            dict(token="fake"),
        ):
            with self.assertRaises(Denied):
                gh.issue(
                    self.release,
                    self.binding,
                    {**self.profile, **changes},
                    private_key=self.pem,
                )
        self.connection.assert_not_called()

    def test_invalid_key_or_app_token_never_sent(self):
        self.jwt_file.write_text("not-an-app-jwt")
        self.pem.chmod(0o644)
        symlink = self.jwt_file.with_suffix(".link")
        symlink.symlink_to(self.jwt_file)
        for options in (
            dict(app_jwt=self.jwt_file),
            dict(private_key=self.pem),
            dict(app_jwt=symlink),
            dict(app_jwt=self.jwt_file, private_key=self.pem),
            dict(app_jwt=None),
        ):
            with self.assertRaises((Denied, OSError)):
                self.issue(**options)
        self.connection.assert_not_called()

    def test_unrelated_or_suspended_installation_never_mints(self):
        valid = self.identity
        for changes in (
            dict(app_id=99),
            dict(id=22),
            dict(account={"login": "other"}),
            dict(suspended_at="yesterday"),
            dict(target_type="Enterprise"),
        ):
            self.identity = {**valid, **changes}
            self.client.reset_mock()
            with self.assertRaises(Denied):
                self.issue()
            self.client.request.assert_called_once()

    def test_invalid_provider_result_is_revoked_without_reissuing(self):
        for field, changes in (
            ("mint", dict(permissions={"contents": "write"})),
            ("mint", dict(permissions={"contents": "read", "actions": "read"})),
            ("mint", dict(repository_selection="all")),
            ("mint", dict(expires_at="2020-01-01T00:00:00Z")),
            ("mint", dict(repositories=[self.repo, self.repo])),
            ("access", dict(total_count=2)),
            ("access", dict(repositories=[dict(self.repo, node_id="other")])),
            ("access", dict(repositories=[dict(self.repo, id=100)])),
            ("access", dict(repositories=[dict(self.repo, full_name="other/project")])),
            ("node", dict(id="other")),
            ("node", dict(object={"oid": "b" * 40})),
            ("graphql", dict(errors=[{"message": "private"}])),
        ):
            obj = getattr(self, field)
            prior = deepcopy(obj)
            obj.update(changes)
            self.client.reset_mock()
            with (
                self.subTest(field=field, changes=changes),
                self.assertRaises((Denied, ValueError)),
            ):
                self.issue()
            obj.clear()
            obj.update(prior)
            self.assertEqual(
                self.client.request.call_args.args[:2],
                ("DELETE", "/installation/token"),
            )
            self.assertEqual(
                sum(
                    call.args[1].endswith("/access_tokens")
                    for call in self.client.request.call_args_list
                ),
                1,
            )

    def test_no_redirect_follow_or_hidden_issuance_retry(self):
        self.client.getresponse.side_effect = [reply(self.identity), reply({}, 302)]
        with self.assertRaises(Denied):
            self.issue()
        self.assertEqual(self.client.request.call_count, 2)
