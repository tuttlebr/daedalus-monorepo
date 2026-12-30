"""Offline behavioral checks; no Kubernetes or provider calls."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from summarize_runs import summarize

spec = importlib.util.spec_from_file_location(
    "capture_runtime", Path(__file__).with_name("capture_runtime.py")
)
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def pod(name, restarts=0):
    return {
        "metadata": {"name": name, "uid": "synthetic-uid"},
        "spec": {"containers": [
            {"name": "app", "image": "fixture", "env": [
                {"name": "PRIVATE", "value": "must-not-persist"}
            ]},
            {"name": "sidecar", "image": "fixture"},
        ]},
        "status": {"phase": "Running", "containerStatuses": [
            {"name": "app", "restartCount": restarts, "imageID": "sha256:fixture"}
        ]},
    }


class CaptureTest(unittest.TestCase):
    def run_capture(self, root, pods, fail_previous=False, extra=(), log=b"timestamp event\n",
                    namespace=None, prefix="switchyard-"):
        calls = []
        real_command = capture.command

        def fake_command(argv, timeout, cwd=None):
            calls.append(argv)
            self.assertGreater(timeout, 0)
            if argv[0] == "git":
                if (Path(argv[2]) / ".git").exists():
                    return real_command(argv, timeout, cwd)
                return 0, b"fixture-sha\n" if "rev-parse" in argv else b"", b""
            self.assertEqual(argv[:6], ["kubectl", "--context", "fixture-context",
                                       "--namespace", namespace or "daedalus", "--request-timeout=15s"])
            if "get" in argv:
                return 0, json.dumps({"items": pods}).encode(), b""
            self.assertIn("logs", argv)
            self.assertTrue(any(arg.startswith("--limit-bytes=") for arg in argv))
            self.assertTrue(any(arg.startswith("--since-time=") for arg in argv))
            if fail_previous and "--previous=true" in argv:
                return 1, b"", b"previous container unavailable"
            return 0, log, b""

        output = io.StringIO()
        old_mask = os.umask(0o077)
        try:
            argv = ["capture", "--context", "fixture-context", "--pod-prefix", prefix, *extra]
            if namespace is not None:
                argv.extend(["--namespace", namespace])
            with patch.object(capture, "ROOT", root), patch.object(capture, "command", fake_command), \
                    patch.object(sys, "argv", argv), \
                    contextlib.redirect_stdout(output):
                code = capture.main()
        finally:
            os.umask(old_mask)
        result = json.loads(output.getvalue())
        directory = Path(result["output"])
        manifest = json.loads((directory / "manifest.json").read_text())
        return code, directory, manifest, calls

    def test_shared_checkout_keeps_raw_logs_in_private_user_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            home = Path(tmp) / "home"
            shared = root / ".artifacts" / "daedalus-co-design"
            shared.mkdir(parents=True)
            shared.chmod(0o770)
            with patch.object(Path, "home", return_value=home):
                code, directory, _, _ = self.run_capture(root, [pod("switchyard-a")])
            self.assertEqual(code, 0)
            self.assertEqual(directory.parent, home / ".local/state/daedalus-co-design")
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
            self.assertFalse(list(shared.iterdir()))

    def test_no_cluster_read_without_private_capture_storage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for parent in (root / ".artifacts", root / ".local/state"):
                shared = parent / "daedalus-co-design"
                shared.mkdir(parents=True)
                shared.chmod(0o770)
            with patch.object(Path, "home", return_value=root), \
                    patch.object(capture, "ROOT", root), \
                    patch.object(capture, "command") as command, \
                    patch.object(sys, "argv", ["capture", "--context", "fixture"]), \
                    patch.object(os, "umask"), \
                    self.assertRaisesRegex(RuntimeError, "private directory"):
                capture.main()
            command.assert_not_called()

    def test_remapped_owner_uses_private_storage_even_with_restrictive_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            home = Path(tmp) / "home"
            shared = root / ".artifacts" / "daedalus-co-design"
            shared.mkdir(parents=True, mode=0o700)
            original = Path.lstat

            def remapped(path):
                info = original(path)
                if path == shared:
                    return os.stat_result((*info[:4], info.st_uid + 1, *info[5:]))
                return info

            with patch.object(Path, "home", return_value=home), \
                    patch.object(Path, "lstat", remapped):
                code, directory, _, _ = self.run_capture(root, [pod("switchyard-a")])
            self.assertEqual(code, 0)
            self.assertEqual(directory.parent, home / ".local/state/daedalus-co-design")
            self.assertFalse(list(shared.iterdir()))

    def test_manifest_covers_parent_and_every_registered_submodule(self):
        # Check the inventory even in CI checkouts with only public components.
        paths = subprocess.check_output(
            ["git", "config", "--file", capture.ROOT / ".gitmodules",
             "--get-regexp", r"^submodule\..*\.path$"],
            text=True,
        )
        registered = {line.split(maxsplit=1)[1] for line in paths.splitlines()}
        with tempfile.TemporaryDirectory() as tmp:
            code, _, manifest, _ = self.run_capture(Path(tmp), [pod("switchyard-a")])
        self.assertEqual(code, 0)
        self.assertEqual(set(manifest["source"]), {".", *registered})

    def test_summary_flags_unrecognized_backend_replica_and_excludes_sidecars(self):
        active = pod("daedalus-backend-first")
        active["spec"]["containers"][0]["name"] = "backend"
        renamed = pod("daedalus-backend-second")
        events = b"".join(
            b"2026-12-01T00:00:00Z " + json.dumps({
                "span": {"run_id": "fixture"}, "fields": {"event": event, "outcome": "completed"}
            }).encode() + b"\n"
            for event in ("run_started", "run_finished")
        )
        with tempfile.TemporaryDirectory() as tmp:
            code, directory, _, _ = self.run_capture(
                Path(tmp), [active, renamed], prefix="daedalus-backend-", log=events
            )
            self.assertEqual(code, 0)
            report = summarize(directory)
        self.assertEqual(report["outcomes"], {"completed": 1})
        self.assertEqual(report["coverage"]["backend_pods_without_matching_logs"], 1)

    def test_replicas_containers_previous_and_private_storage(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, directory, manifest, calls = self.run_capture(
                Path(tmp), [pod("switchyard-a", 1), pod("switchyard-b"), pod("unrelated")]
            )
            self.assertEqual(code, 0)
            self.assertEqual(len(manifest["pods"]), 2)
            logs = [c for c in calls if "logs" in c]
            self.assertEqual(len(logs), 5)
            self.assertEqual(sum("--previous=true" in c for c in logs), 1)
            self.assertEqual(directory.parent, Path(tmp) / ".artifacts/daedalus-co-design")
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
            self.assertFalse((directory / "pod-discovery.stdout").exists())
            for file in directory.iterdir():
                self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
                self.assertNotIn("must-not-persist", file.read_text())

    def test_partial_failure_preserves_success_and_reports_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, directory, manifest, _ = self.run_capture(
                Path(tmp), [pod("switchyard-a", 1)], fail_previous=True)
            self.assertEqual(code, 2)
            self.assertTrue((directory / "switchyard-a--app--current.stdout").read_bytes())
            self.assertTrue(any("Command failed" in g for g in manifest["gaps"]))

    def test_sandbox_provenance_and_explicit_log_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "submodules/daedalus-sandbox/tooling/verify.py"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"synthetic checker source\n")
            code, _, manifest, calls = self.run_capture(
                root, [pod("switchyard-a"), pod("llm-sandbox-a")],
                extra=("--pod-prefix", "llm-sandbox-"))
            self.assertEqual(code, 0)
            self.assertEqual(manifest["source"]["submodules/daedalus-sandbox"],
                             {"head": "fixture-sha", "status": ""})
            self.assertEqual(manifest["source_sha256"][str(path.relative_to(root))],
                             hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertTrue(any("logs" in c and "llm-sandbox-a" in c for c in calls))

    def test_context_provenance_hashes_contracts_without_loading_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = root / "submodules/daedalus-context"
            contract = context / "stack/rag-schema.yaml"
            contract.parent.mkdir(parents=True)
            contract.write_bytes(b"embedding: synthetic-fixture\n")
            (context / ".env").write_text("PRIVATE=must-not-persist\n")
            code, directory, manifest, calls = self.run_capture(
                root, [pod("switchyard-a"), pod("nemotron-retriever-a"), pod("unselected-context-a")],
                extra=("--pod-prefix", "nemotron-retriever-"))
            self.assertEqual(code, 0)
            self.assertEqual(manifest["source"]["submodules/daedalus-context"],
                             {"head": "fixture-sha", "status": ""})
            self.assertEqual(manifest["source_sha256"][str(contract.relative_to(root))],
                             hashlib.sha256(contract.read_bytes()).hexdigest())
            self.assertNotIn(str((context / ".env").relative_to(root)), manifest["source_sha256"])
            self.assertTrue(any("logs" in c and "nemotron-retriever-a" in c for c in calls))
            self.assertFalse(any("logs" in c and "unselected-context-a" in c for c in calls))
            for file in directory.iterdir():
                self.assertNotIn("must-not-persist", file.read_text())

    def test_route_fragment_changes_are_in_source_fingerprints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gateway = root / "submodules/daedalus-switchyard"
            fragment = gateway / "config/routing/policy.toml"
            fragment.parent.mkdir(parents=True)
            fragment.write_text('schema_version = 1\n')
            (gateway / ".env").write_text("PRIVATE=must-not-persist\n")
            _, _, before, _ = self.run_capture(root, [pod("switchyard-a")])
            fragment.write_text('schema_version = 2\n')
            _, _, after, _ = self.run_capture(root, [pod("switchyard-a")])
            key = str(fragment.relative_to(root))
            self.assertNotEqual(before["source_sha256"][key], after["source_sha256"][key])
            self.assertNotIn(str((gateway / ".env").relative_to(root)), after["source_sha256"])

    def test_memory_and_serving_source_provenance_and_selected_namespace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hindsight = root / "submodules/daedalus-hindsight"
            dynamo = root / "submodules/daedalus-dynamo"
            chart = hindsight / "charts/daedalus-hindsight/values.yaml"
            layer = dynamo / "values/_shared/engine.yaml"
            agent = root / "submodules/daedalus-agent"
            context = root / "submodules/daedalus-context"
            inputs = [
                (hindsight, chart), (dynamo, layer),
                (agent, agent / "builder/runtime/resources/memory-policy.json"),
                (context, context / "nemotron-retriever/chart/values-daedalus.yaml"),
            ]
            for repo, source in inputs:
                source.parent.mkdir(parents=True)
                source.write_bytes(b"revision: one\n")
                subprocess.run(["git", "init", "-q", repo], check=True)
                subprocess.run(["git", "-C", repo, "add", source.relative_to(repo)], check=True)
                subprocess.run(["git", "-C", repo, "-c", "user.name=Fixture",
                                "-c", "user.email=fixture@example.invalid",
                                "-c", "commit.gpgSign=false", "commit", "-qm", "fixture"], check=True)
            (dynamo / "values/site-local.yaml").write_text("PRIVATE: must-not-persist\n")
            (hindsight / ".env").write_text("PRIVATE=must-not-persist\n")
            for filename in ["docker/apply_recall_limit.py", "docker/daedalus_recall.py",
                             "docker/apply_context_patch.py", "docker/daedalus_context.py", "docker/runtime_root.py",
                             "docker/recall_intent.py", "scripts/verify_runtime_scan.py",
                             "scripts/constellation.py", "scripts/constellation_core.py",
                             "scripts/install-preferences.sh", "scripts/preferences.sql", "scripts/constellation-runtime.py",
                             "docker/apply_json_patch.py", "docker/hindsight-build.txt",
                             "tools/hindsight-mental-models/daedalus-agent-profile.json",
                             "scripts/refresh-runtime.py", "config/constellation-eval.json"]:
                patch_source = hindsight / filename
                patch_source.parent.mkdir(parents=True, exist_ok=True)
                patch_source.write_bytes(b"synthetic fixture\n")
                subprocess.run(["git", "-C", hindsight, "add", patch_source], check=True)
                inputs.append((hindsight, patch_source))
            (hindsight / "docker/local.py").write_text("PRIVATE=must-not-persist\n")
            (hindsight / "config/local.json").write_text("PRIVATE=must-not-persist\n")
            layer.write_bytes(b"revision: two\n")
            code, directory, manifest, calls = self.run_capture(
                root, [pod("mx-fixture-worker"), pod("unrelated")],
                namespace="daedalus-dynamo", prefix="mx-fixture-",
            )
            self.assertEqual(code, 0)
            self.assertEqual(manifest["namespace"], "daedalus-dynamo")
            logged_pods = [cmd[cmd.index("logs") + 1] for cmd in calls if "logs" in cmd]
            self.assertEqual(logged_pods, ["mx-fixture-worker"] * 2)
            for repo, source in inputs:
                state = manifest["source"][str(repo.relative_to(root))]
                head = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True)
                self.assertEqual(state["head"], head.strip())
                self.assertEqual(manifest["source_sha256"][str(source.relative_to(root))],
                                 hashlib.sha256(source.read_bytes()).hexdigest())
            dynamo_state = manifest["source"][str(dynamo.relative_to(root))]
            self.assertIn("values/_shared/engine.yaml", dynamo_state["status"])
            self.assertEqual(set(manifest["source_sha256"]),
                             {str(source.relative_to(root)) for _, source in inputs})
            self.assertNotIn("must-not-persist", (directory / "manifest.json").read_text())
            empty = dynamo / "uninitialized"
            empty.mkdir()
            self.assertEqual(capture.source_state(empty), {"head": None, "status": None})

    def test_empty_capture_scope_is_rejected_before_discovery(self):
        for option in ("--context", "--namespace", "--pod-prefix"):
            argv = ["capture", "--context", "fixture-context", option, ""]
            with self.subTest(option=option), patch.object(sys, "argv", argv), \
                    patch.object(capture, "command") as run, contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    capture.main()
                run.assert_not_called()

    def test_bounds_and_missing_scope_are_not_passes(self):
        for pods, extra, expected in (
            ([], (), "No matching pods"),
            ([pod("switchyard-a"), pod("switchyard-b")], ("--max-pods", "1"), "Pod limit"),
            ([pod("switchyard-a")], ("--tail", "1"), "possible truncation"),
        ):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as tmp:
                code, _, manifest, _ = self.run_capture(Path(tmp), pods, extra=extra)
                self.assertEqual(code, 2)
                self.assertTrue(any(expected in g for g in manifest["gaps"]))

    def test_empty_logs_are_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, manifest, _ = self.run_capture(Path(tmp), [pod("switchyard-a")], log=b"")
            self.assertEqual(code, 2)
            self.assertTrue(any("No logs" in g for g in manifest["gaps"]))

    def test_command_timeout_is_bounded_and_reported(self):
        code, _, error = capture.command(
            [sys.executable, "-c", "import time; time.sleep(10)"], timeout=0.05)
        self.assertEqual(code, 124)
        self.assertIn(b"Capture timeout", error)

    def test_total_deadline_prevents_further_cluster_reads(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(capture.time, "monotonic", side_effect=[0, 2]):
            code, _, manifest, calls = self.run_capture(
                Path(tmp), [pod("switchyard-a")], extra=("--budget-seconds", "1"))
            self.assertEqual(code, 2)
            self.assertTrue(any("Budget exhausted" in g for g in manifest["gaps"]))
            self.assertFalse(any(c[0] == "kubectl" for c in calls))


if __name__ == "__main__":
    unittest.main()
