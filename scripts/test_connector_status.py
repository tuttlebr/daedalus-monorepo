"""Exercise the operator command with a synthetic signed K1 target and no cluster."""

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import connector_status as cli
from connector_tests.test_release import fixture
from connectors.contract import Denied, decode, encode
from connectors.release import inventory, sha


class ConnectorStatus(unittest.TestCase):
    def setUp(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        bundle = work / "bundle"
        bundle.mkdir()
        index, sign = fixture(bundle)
        trust = work / "trust.json"
        (bundle / "trust").rename(trust)
        scope = {
            "owner": "alice",
            "cluster": "site-kubernetes",
            "namespace": cli.NAMESPACE,
            "deployment": cli.TARGET,
            "uid": "target-uid",
        }
        target = {"operation": cli.OPERATION, "resource": "synthetic"}
        binding = dict(
            **target,
            scope=scope,
            owner="alice",
            credential_version="v1",
            account=f"system:serviceaccount:daedalus:{cli.ACCOUNT}",
            peer={
                "host": "kubernetes.default.svc",
                "port": 443,
                "address": "192.0.2.1",
            },
        )
        builds = decode((bundle / "builds.json").read_bytes())
        design = (bundle / "service-connections.md").read_bytes()
        raw = encode(inventory(design, [binding], builds))
        (bundle / "bindings.json").write_bytes(encode([binding]))
        (bundle / "inventory.json").write_bytes(raw)
        index["bundle_sha256"] = sha(raw)
        sign()

        self.digest = sha((bundle / "review.json").read_bytes())
        self.image = "test@sha256:" + builds["authority_image"]
        self.entry = cli.describe(**target, scope=scope, decision="Allow")
        self.ticket = work / "k1-ticket.json"
        (work / "callers").mkdir()
        for role in ("host", "enrollment"):
            token = work / "callers" / (role + ".token")
            token.write_text(role * 11)
            token.chmod(0o600)
        args = ["status", str(work), "--trust", str(trust), "--context", "test"]
        self.enterContext(patch.object(sys, "argv", args))
        self.enterContext(patch("subprocess.check_output", side_effect=self.kube))
        self.calls = []
        self.state = "completed"
        self.ready = 1
        self.output = self.enterContext(redirect_stdout(io.StringIO()))

    def kube(self, cmd, *, input, **kwargs):
        self.assertIn("--context=test", cmd)
        self.assertTrue(any(arg.startswith("--request-timeout=") for arg in cmd))
        for value in ("host" * 11, "enrollment" * 11, "machine-token", "alice"):
            self.assertNotIn(value, str(cmd))
        if "current-context" in cmd:
            return b"test\n"
        if "service" in cmd:
            return encode(
                {"spec": {"ports": [{"port": 443}], "clusterIP": "192.0.2.1"}}
            )
        self.assertIn("--namespace=daedalus", cmd)
        if "deployment.apps" in cmd:
            return f"target-uid||2|2|1|{self.ready}|1|1".encode()
        if "pods" in cmd:
            pod = {
                "metadata": {
                    "name": "canary",
                    "uid": "pod-uid",
                    "annotations": {"daedalus.ai/connector-review-sha256": self.digest},
                },
                "spec": {
                    "serviceAccountName": cli.ACCOUNT,
                    "automountServiceAccountToken": False,
                    "containers": [{"name": "authority", "image": self.image}],
                },
                "status": {
                    "phase": "Running",
                    "conditions": [{"type": "Ready", "status": "True"}],
                },
            }
            return encode({"items": [pod]})
        if "create" in cmd:
            self.assertIn("--bound-object-uid=pod-uid", cmd)
            self.assertIn("--bound-object-name=canary", cmd)
            self.assertIn("--duration=10m", cmd)
            return b"machine-token"
        self.assertEqual(cmd[-1], cli.RELAY)
        uid, packet = input.splitlines()
        self.assertEqual(uid, b"pod-uid")
        frame = decode(packet)
        action = frame["action"]
        self.calls.append(action)
        if action == "dispatch":
            self.assertEqual(self.ticket.stat().st_mode & 0o777, 0o600)
            self.assertEqual(
                decode(self.ticket.read_bytes())["ticket"], frame["params"]["ticket"]
            )
            raise subprocess.TimeoutExpired("kubectl", 75)
        values = {
            "catalog": {"operations": [self.entry] if "connect" in self.calls else []},
            "connect": {"connected": True},
            "propose": {"state": "ready", "ticket": "t" * 43},
            "receipt": {
                "state": self.state,
                "result": {
                    "uid": "target-uid",
                    "ready": 1,
                    "replicas": 1,
                    "available": 1,
                    "updated": 1,
                    "observed": True,
                },
            },
            "disconnect": {"connected": False},
        }
        return encode({"ok": True, "value": values[action]})

    def test_lost_response_uses_receipt_and_releases_known_complete_ticket(self):
        cli.main()
        self.assertEqual(
            decode(self.output.getvalue()),
            {"ready": 1, "replicas": 1, "available": 1, "updated": 1, "observed": True},
        )
        self.assertEqual(self.calls[-3:], ["dispatch", "receipt", "disconnect"])
        self.assertFalse(self.ticket.exists())

    def test_uncertain_ticket_prevents_reenrollment_and_redispatch(self):
        self.state = "uncertain"
        for _ in range(2):
            with self.assertRaises(Denied):
                cli.main()
        self.assertTrue(self.ticket.exists())
        self.assertEqual(
            self.calls,
            [
                "catalog",
                "connect",
                "catalog",
                "propose",
                "dispatch",
                "receipt",
                "receipt",
            ],
        )

    def test_changed_counts_still_close_a_completed_read(self):
        self.ready = 0
        with self.assertRaises(Denied):
            cli.main()
        self.assertEqual(self.calls[-1], "disconnect")
        self.assertFalse(self.ticket.exists())

    def test_unpinned_image_never_receives_a_frame(self):
        self.image = "test:latest"
        with self.assertRaises(Denied):
            cli.main()
        self.assertFalse(self.calls)
