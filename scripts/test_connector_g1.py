"""Exercise G1 preparation, review and admission with an isolated owner home."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import connector_g1 as g1
import connector_review as review
from connector_cluster import Candidate
from connectors.contract import Denied, decode, encode
from connectors.release import sha
from cryptography.exceptions import InvalidSignature

COMMIT = "ab" * 20
ADDRESS = "10.43.12.99"
GITHUB = "140.82.121.6"
IDENTITY = (123, "R_123", 7, 3)


class GitHubAdmission(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(
            patch.dict(os.environ, HOME=str(self.home), XDG_STATE_HOME=str(self.home))
        )
        self.enterContext(redirect_stdout(io.StringIO()))
        self.state = self.home / "controller"
        self.state.mkdir(mode=0o700)
        self.root = self.home / "reviews"
        self.trust = self.home / ".config/daedalus/connector-release/trust.json"
        builds = {
            key: sha(key.encode())
            for key in (
                "runtime",
                "frontend",
                "worker",
                "scheduler",
                "authority_image",
                "egress",
            )
        }
        self.k1 = SimpleNamespace(
            image="registry.example/authority@sha256:" + builds["authority_image"],
            builds=builds,
            owner="alice",
        )
        self.cluster = Mock()
        self.cluster.get.side_effect = lambda kind, name: (
            {"spec": {"cidrs": ["10.43.0.0/16"]}}
            if kind.startswith("servicecidrs.")
            else self.cluster.get.return_value
        )
        self.cluster.get.return_value = None
        self.cluster.kube.side_effect = lambda *args, data: data
        self.git = self.enterContext(patch.object(g1, "run"))
        self.git.side_effect = [
            (COMMIT + "\n").encode(),
            (COMMIT + "\trefs/heads/main\n").encode(),
        ]
        self.enterContext(patch.object(g1.socket, "gethostbyname", return_value=GITHUB))
        self.discover = self.enterContext(
            patch.object(g1.github, "discover", return_value=IDENTITY)
        )
        self.enterContext(
            patch(
                "socket.create_connection",
                side_effect=AssertionError("unexpected network request"),
            )
        )

    def prepare(self):
        return g1.prepare(self.cluster, self.k1, self.state, self.root)

    def signed(self):
        work = self.prepare()
        self.discover.assert_called_once_with(GITHUB, g1.REPOSITORY, COMMIT)
        self.discover.reset_mock()
        with (
            patch("builtins.input", side_effect=["ALL", "45", "SIGN", "yes"]),
            patch("getpass.getpass", return_value="synthetic temporary fixture"),
        ):
            review.review(work, resume=True)
        return Candidate(work, self.trust)

    def test_preparation_creates_an_unsigned_candidate_using_only_dry_run_metadata(
        self,
    ):
        work = self.prepare()
        self.cluster.get.assert_any_call("service", g1.SERVICE)
        self.cluster.get.assert_any_call("servicecidrs.networking.k8s.io", "kubernetes")
        self.cluster.kube.assert_called_once()
        self.assertIn("--dry-run=server", self.cluster.kube.call_args.args)
        self.assertEqual((self.state / "pending").read_text(), str(work))
        bundle = work / "bundle"
        records = decode((bundle / "review.json").read_bytes())["records"]
        self.assertEqual(len(records), 44)
        self.assertEqual({row["verdict"] for row in records.values()}, {"blocked"})
        self.assertFalse((bundle / "signatures.json").exists())
        self.assertFalse(self.trust.exists())
        (binding,) = decode((bundle / "bindings.json").read_bytes())
        self.assertEqual(binding["account"], "github-public:123")
        self.assertEqual(
            binding["scope"],
            {"owner": "alice", "repository_id": "R_123", "base": COMMIT},
        )
        ip = decode(self.cluster.kube.call_args.kwargs["data"])["spec"]["clusterIP"]
        self.assertTrue(ip.startswith("10.43."))
        self.assertEqual(
            binding["peer"], {"host": g1.HOST, "address": ip, "port": 8443}
        )
        self.assertEqual(binding["operation"], "github.read_commit")

    def test_bad_server_address_does_not_produce_a_review(self):
        self.cluster.kube.side_effect = None
        self.cluster.kube.return_value = encode({"spec": {"clusterIP": "10.0.0.1"}})
        with self.assertRaises(Denied):
            self.prepare()
        self.assertFalse((self.state / "pending").exists())

    def test_signed_preflight_and_scoped_credential_roundtrip(self):
        self.cluster.get.return_value = {
            "metadata": {
                "annotations": {"meta.helm.sh/release-name": g1.chart.RELEASE}
            },
            "spec": {"clusterIP": ADDRESS},
        }
        plan = self.signed()
        self.cluster.kube.assert_not_called()
        g1.preflight(plan, self.state)
        self.discover.assert_called_once_with(GITHUB, g1.REPOSITORY, COMMIT)
        self.assertEqual(plan.expected, {"oid": COMMIT, "additions": 7, "deletions": 3})
        self.assertEqual(plan.values["reviewSha256"], plan.version)
        self.assertEqual(plan.values["address"], ADDRESS)
        self.assertEqual(plan.values["githubIP"], GITHUB)
        self.assertTrue(plan.rendered)

        def files(kind, purpose):
            return plan.objects[
                kind, f"{g1.chart.RELEASE}-{purpose}-{plan.version[:16]}"
            ]

        self.assertEqual(files("ConfigMap", "code"), g1.sources())
        self.assertEqual(set(files("Secret", "tls")), {"tls.crt", "tls.key"})
        self.assertEqual(
            sha(files("Secret", "trust")["ca.crt"]), plan.boundary["ca_sha256"]
        )
        self.assertFalse(g1.credentials(plan, self.state, create=False))
        self.assertTrue(g1.credentials(plan, self.state, create=True))
        token, expires = plan.credential
        self.assertLess(expires, plan.index["expires"])
        registration = files("Secret", "registry")["registry.json"]
        self.assertNotIn(token.encode(), registration)
        self.assertEqual(
            decode(registration),
            {
                sha(token.encode()): {
                    **{k: plan.binding[k] for k in g1.receiver.FIELDS},
                    "expires": expires,
                }
            },
        )
        second = Candidate(plan.path, self.trust)
        self.assertTrue(g1.credentials(second, self.state, create=False))
        self.assertEqual(second.credential, plan.credential)

    def test_replaced_signed_review_or_report_is_rejected(self):
        plan = self.signed()
        for name, failure in (
            ("bundle/review.json", InvalidSignature),
            ("tests.md", ValueError),
        ):
            with self.subTest(name=name):
                path = plan.path / name
                data = path.read_bytes()
                path.write_bytes(data + b"\n")
                with self.assertRaises(failure):
                    Candidate(plan.path, self.trust)
                path.write_bytes(data)
        self.discover.assert_not_called()

    def test_preflight_refuses_receiver_code_drift_including_during_staging(self):
        plan = self.signed()
        code = g1.sources()
        changed = {**code, "connector_receiver.py": b"unexpected change"}
        for files in ([changed], [code, changed]):
            with (
                patch.object(g1, "sources", side_effect=files),
                self.assertRaises(Denied),
            ):
                g1.preflight(plan, self.state)
        self.discover.assert_not_called()

    def test_signed_unexpected_peer_rejected_before_discovery(self):
        with patch.object(g1, "HOST", "another.example.test"):
            plan = self.signed()
        with self.assertRaises(Denied):
            g1.preflight(plan, self.state)
        self.discover.assert_not_called()

    def test_substituted_tls_and_repository_identity_rejected(self):
        plan = self.signed()
        root = self.state / "tls"
        key = root / plan.boundary["ca_sha256"] / "tls.key"
        original = key.read_bytes()
        replacement = root / g1.tls.create(root, g1.HOST) / "tls.key"
        key.write_bytes(replacement.read_bytes())
        with self.assertRaises(ValueError):
            g1.preflight(plan, self.state)
        self.discover.assert_not_called()
        key.write_bytes(original)
        for changed in ((999, "R_123", 7, 3), (123, "R_999", 7, 3)):
            self.discover.return_value = changed
            with self.assertRaises(Denied):
                g1.preflight(plan, self.state)

    def test_stale_origin_main_and_unowned_service_are_rejected(self):
        self.git.side_effect = [
            COMMIT.encode(),
            b"moved refs/heads/main",
            COMMIT.encode(),
            (COMMIT + " refs/heads/main").encode(),
        ]
        with self.assertRaises(Denied):
            self.prepare()
        self.discover.assert_not_called()
        self.cluster.get.return_value = {
            "metadata": {"annotations": {"meta.helm.sh/release-name": "someone-else"}},
            "spec": {"clusterIP": ADDRESS},
        }
        with self.assertRaises(Denied):
            self.prepare()
        self.assertEqual(list(self.state.iterdir()), [])
