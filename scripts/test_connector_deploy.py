"""Exercise connector deployment with an in-memory cluster and synthetic inputs."""

import io
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import connector_cluster as cluster
import connector_deploy as deploy
from connectors.contract import Denied, decode, encode


class FakeCluster(cluster.Cluster):
    def __init__(self):
        self.calls = []
        self.resources = {}
        self.revisions = [{}]
        self.boundary = Mock()
        self.authority = Mock(return_value="ready-pod")
        self.journal = Mock(return_value=b"fake-backup")
        self.workloads = Mock()
        self.wait_registry = Mock()

    def live(self, name):
        return len(self.revisions) - 1, self.revisions[-1]

    def get(self, kind, name, namespace="daedalus"):
        return self.resources.get((kind.lower(), name))

    def kube(self, *args, namespace="daedalus", data=b""):
        if args[:3] == ("replace", "-f", "-"):
            obj = decode(data)
            self.resources["secret", obj["metadata"]["name"]] = obj
            self.calls.append("rotate")
            return
        self.assert_create(args)
        obj = decode(data)
        name = obj["metadata"]["name"]
        kind = obj["kind"].lower()
        if kind == "persistentvolumeclaim":
            kind = "pvc"
            obj["status"] = {"phase": "Bound"}
        if (kind, name) in self.resources:
            raise AssertionError("Overwrote resources")
        self.resources[kind, name] = obj
        self.calls.append(kind)

    @staticmethod
    def assert_create(args):
        if args[:3] != ("create", "-f", "-"):
            raise AssertionError("Unexpected write")

    def helm(self, verb, *args, data=b""):
        if verb == "get":
            return b"fake-values"
        if verb == "rollback":
            self.revisions.append(self.revisions[int(args[1])])
        else:
            if "--atomic" not in args or "-f" not in args:
                raise AssertionError("Expected an atomic installation from stdin")
            self.revisions.append(decode(data))
        self.calls.append(verb)


class Deployment(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.fd = self.enterContext(cluster.locked(self.state))
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))
        self.read = self.enterContext(patch.object(deploy, "read"))
        self.client = FakeCluster()
        self.plan = SimpleNamespace(
            name="daedalus-connector-k1",
            code="k1",
            owner="fixture",
            version="b" * 64,
            values=dict(enabled=True, reviewSha256="b" * 64, image="test"),
            release=Mock(),
            chart=cluster.K1,
            image="test",
            path=self.state / "candidate",
            objects={("Secret", "test-release"): {"review.json": b"public"}},
        )

    def run_command(self, action="deploy"):
        deploy.apply_release(self.client, self.plan, self.state, self.fd, action)

    def renew(self):
        self.plan.path = self.state / "renewed"
        self.plan.version = "c" * 64
        self.plan.values = dict(self.plan.values, reviewSha256=self.plan.version)
        self.plan.objects = {("Secret", "other-release"): {"review.json": b"renewed"}}

    def test_first_install_idempotence_and_no_token_in_helm(self):
        self.run_command("deploy-check")
        self.assertFalse(self.client.calls)
        self.assertFalse(list(self.state.iterdir()))
        self.run_command()
        self.assertEqual(
            self.client.calls,
            ["install", "secret", "secret", "pvc", "secret", "upgrade"],
        )
        self.assertFalse(self.client.revisions[1]["enabled"])
        self.assertEqual(self.client.revisions[2], self.plan.values)
        for role in ("host", "enrollment"):
            token = cluster.status.private(self.state / "callers" / (role + ".token"))
            self.assertNotIn(token, encode(self.client.revisions))
            self.assertNotIn(token, str(self.client.resources).encode())
        self.run_command()
        self.assertEqual(len(self.client.revisions), 3)
        self.read.assert_called_once()

    def test_renewal_preserves_database_key_and_takes_backup(self):
        self.run_command()
        key = self.client.get("secret", self.plan.name + "-store")
        self.renew()
        self.run_command()
        self.assertIs(self.client.get("secret", self.plan.name + "-store"), key)
        self.assertEqual(len(list(self.state.glob("before-*/journal.db"))), 1)
        self.assertEqual(self.client.calls.count("upgrade"), 2)

    def test_rotation_resumes_if_secret_projection_was_delayed(self):
        self.run_command()
        path = self.state / "callers" / "host.token"
        prior = path.read_bytes()
        self.client.wait_registry.side_effect = [TimeoutError, None]
        with patch("time.time", return_value=time.time() + 30 * 86400):
            with self.assertRaises(TimeoutError):
                self.run_command()
            self.assertEqual(prior, path.read_bytes())
            self.assertTrue((self.state / "rotation.json").is_file())
            self.run_command()
        self.assertNotEqual(prior, path.read_bytes())
        self.assertFalse((self.state / "rotation.json").exists())
        self.assertEqual(self.client.calls.count("rotate"), 1)
        self.assertEqual(self.client.calls.count("upgrade"), 1)

    def test_verification_failure_restores_previous_release_and_pointer(self):
        self.run_command()
        original = self.plan.path
        self.renew()
        self.read.side_effect = Denied
        with self.assertRaises(Denied):
            self.run_command()
        self.assertEqual(self.client.calls[-1], "rollback")
        self.assertEqual(self.client.revisions[-1], self.client.revisions[2])
        self.assertEqual((self.state / "current").read_text(), str(original))

    def test_unresolved_receipt_keeps_new_revision_until_recovered(self):
        self.run_command()
        self.renew()
        path = self.state / "k1-ticket.json"

        def uncertain(*args):
            path.write_text("pending")
            raise Denied()

        self.read.side_effect = uncertain
        with self.assertRaises(Denied):
            self.run_command()
        self.assertEqual(self.client.calls[-1], "upgrade")
        with self.assertRaises(SystemExit):
            self.run_command()
        self.assertEqual((self.state / "current").read_text(), str(self.plan.path))

    def test_refuses_immutable_collision_or_wrong_workload(self):
        self.client.resources["secret", "test-release"] = {
            "immutable": True,
            "data": {},
        }
        with self.assertRaises(Denied):
            self.run_command()
        self.assertFalse(self.client.calls)
        self.client.resources.clear()
        self.run_command()
        self.client.workloads.side_effect = Denied
        with self.assertRaises(Denied):
            self.run_command()
        self.assertEqual(self.client.calls.count("upgrade"), 1)

    def test_no_automatic_rekey_of_an_orphaned_volume(self):
        self.client.resources["pvc", self.plan.name + "-state"] = {}
        with self.assertRaises(Denied):
            self.run_command()
        self.assertFalse(self.client.calls)

    def test_recover_disabled_stage(self):
        self.client.revisions.append({"enabled": False})
        self.run_command()
        self.assertFalse(self.client.revisions[2]["enabled"])
        self.assertTrue(self.client.revisions[3]["enabled"])

    def test_unattended_deploy_cannot_sign_pending_review(self):
        state = self.state / "connector-g1"
        state.mkdir()
        draft = self.state / "connector-owner-pending"
        draft.mkdir()
        cluster.replace(state / "pending", str(draft).encode())
        with (
            patch.object(deploy.sys.stdin, "isatty", return_value=False),
            patch.object(deploy.review, "review", side_effect=AssertionError),
        ):
            with self.assertRaisesRegex(SystemExit, "Unsigned"):
                deploy.select(self.state, state, "deploy", None)

    def test_permissions_and_service_exposure(self):
        safe = b"deployments.apps [] [daedalus-backend-default] [get]\n"
        cluster.effective_permissions(safe, "k1")
        cluster.effective_permissions(b"", "g1")
        for bad in (
            b"",
            safe + b"deployments.apps [] [] [get]\n",
            safe + b"secrets [] [] [get]\n",
        ):
            with self.assertRaises(Denied):
                cluster.effective_permissions(bad, "k1")
        with self.assertRaises(Denied):
            cluster.effective_permissions(safe, "g1")
        with self.assertRaises(Denied):
            cluster.no_service(
                [{"spec": {"selector": {"app": "auth"}}}],
                {"app": "auth", "name": "auth"},
            )

    def test_refuse_extra_container_or_changed_command(self):
        expected = {
            "containers": [{"env": [], "readinessProbe": {}, "command": ["read"]}]
        }
        actual = {
            "containers": [
                dict(
                    expected["containers"][0],
                    terminationMessagePolicy="File",
                    terminationMessagePath="/dev/termination-log",
                    readinessProbe=dict(successThreshold=1),
                )
            ]
        }
        cluster.check_spec(actual, expected)
        actual["containers"][0]["command"] = ["other"]
        with self.assertRaises(Denied):
            cluster.check_spec(actual, expected)
        actual["containers"].append({})
        with self.assertRaises(Denied):
            cluster.check_spec(actual, expected)
