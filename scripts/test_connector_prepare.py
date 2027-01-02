"""Build only synthetic unsigned candidates and exercise the existing review UI."""

import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import connector_prepare as cli
from connectors.contract import Denied, decode, encode
from connectors.policy import ADAPTERS, CEILING, classify
from connectors.release import inventory, sha


def profiles():
    scopes = {
        op: scope
        for row, op, _, scope in cli.cases()
        if cli.EXPECTED[row] != ("Deny", "Deny")
    }
    branch = scopes["github.push_files"].copy()
    del branch["paths"], branch["ref_id"]
    scopes["github.create_branch"] = branch
    common = dict(owner="alice", run="$run", conversation="$conversation")
    scopes["sandbox.check"] = dict(common, profile="commands")
    session = dict(common, profile="compute-offline-v1")
    scopes["sandbox.status"] = dict(session, runId="example")
    scopes["sandbox.create"] = session
    write = dict(session, sessionId="test", generation=1, path="main.py")
    scopes["sandbox.write"] = write
    scopes["sandbox.submit"] = dict(write, max_seconds=10)
    writer = dict(
        owner="alice",
        run="$run",
        rule="rule-1",
        revision="v1",
        source_grants=["target"],
        attempt="$verified",
        renderer="custom-html-v1",
        profile="commands",
        writer_sha256=sha(b"fixture"),
        max_seconds=10,
    )
    scopes["sandbox.writer"] = writer
    scopes["sandbox.collect"] = dict(writer, writer_receipt="$verified")
    scopes["sandbox.deliver"] = dict(
        scopes["sandbox.collect"],
        profile="report-publication-v1",
        collector_receipt="$verified",
        validated_sha256="$verified",
    )
    return [
        dict(
            owner="alice",
            resource="target",
            operation=op,
            account="test",
            peer=dict(host="test.example", address="192.0.2.1", port=443),
            credential_version="v1",
            scope=scope,
        )
        for op, scope in scopes.items()
    ]


class Preparation(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(
            patch.dict(os.environ, HOME=str(self.root), XDG_STATE_HOME=str(self.root))
        )
        self.source = self.root / "input"
        self.source.mkdir(mode=0o700)
        self.output = self.root / "output"
        self.bindings = profiles()
        boundary = encode({"peers": [self.bindings[0]["peer"]]}) + b"\n"
        self.builds = {
            name: sha(name.encode())
            for name in (
                "worker",
                "runtime",
                "authority_image",
                "frontend",
                "scheduler",
            )
        }
        self.builds["egress"] = sha(boundary)
        reference = (
            f"registry.test:5000/canary@sha256:{self.builds['authority_image']}\n"
        )
        (self.source / "authority.ref").write_text(reference)
        (self.source / "boundary.json").write_bytes(boundary)
        (self.source / "bindings.json").write_bytes(encode(self.bindings))
        (self.source / "builds.json").write_bytes(encode(self.builds))

    def test_real_fixture_dispatch_all_rows_preserves_scope_without_approval(self):
        (self.source / "ignore.me").write_text("unrelated")
        self.assertEqual(
            {b["operation"] for b in self.bindings},
            {op for op in ADAPTERS if set(CEILING[classify(op)].values()) != {"Deny"}},
        )
        with (
            patch("socket.create_connection", side_effect=AssertionError),
            patch("connector_review.signing_key", side_effect=AssertionError),
        ):
            work = cli.prepare(self.source)
            self.assertEqual(work.parent, self.root / "daedalus-co-design")
            self.assertTrue(work.name.startswith("connector-owner-"))
            with (
                redirect_stdout(io.StringIO()),
                patch("builtins.input", side_effect=["q"]),
            ):
                cli.review.review(work, resume=True)
        files = {str(p.relative_to(work)) for p in work.rglob("*") if p.is_file()}
        self.assertEqual(
            files,
            {
                "bundle/bindings.json",
                "bundle/builds.json",
                "bundle/service-connections.md",
                "bundle/inventory.json",
                "bundle/review.json",
                "tests.md",
                "authority/authority.ref",
                "inputs/boundary.json",
            },
        )
        for path in (work, *work.rglob("*")):
            self.assertEqual(path.stat().st_mode & 0o077, 0)
            if (self.source / path.name).is_file():
                self.assertEqual(
                    path.read_bytes(), (self.source / path.name).read_bytes()
                )
        design = cli.audit.DESIGN.read_bytes()
        raw = (work / "bundle/inventory.json").read_bytes()
        self.assertEqual(decode(raw), inventory(design, self.bindings, self.builds))
        draft = decode((work / "bundle/review.json").read_bytes())
        evidence = (work / "tests.md").read_bytes()
        self.assertEqual(draft["report_sha256"], sha(evidence))
        self.assertEqual(draft["expires"], 0)
        self.assertEqual(len(draft["records"]), 44)
        self.assertIn(b"GET \xe2\x86\x92 PUT", evidence)
        for record in draft["records"].values():
            self.assertEqual(record["verdict"], "blocked")
            self.assertIsNone(record["owner_review"])
            self.assertTrue(record["report"].startswith("../tests.md#L"))

    def test_reject_incomplete_or_unsafe_profiles_and_hash_drift(self):
        first = self.bindings[0]
        for invalid in (
            [],
            [first, first],
            [dict(first, operation="github.unknown")],
            [dict(first, operation="github.create_pull_request")],
            [dict(first, scope=dict(first["scope"], token="test"))],
            [dict(first, scope=dict(first["scope"], unused="test"))],
            [dict(first, account="github_pat_" + "a" * 40)],
            [dict(first, scope=dict(first["scope"], owner="other"))],
        ):
            (self.source / "bindings.json").write_bytes(encode(invalid))
            with self.assertRaises(Denied):
                cli.prepare(self.source, self.output)
        (self.source / "bindings.json").write_bytes(encode([first]))
        for field in ("authority_image", "egress"):
            (self.source / "builds.json").write_bytes(
                encode({**self.builds, field: "0" * 64})
            )
            with self.assertRaises(Denied):
                cli.prepare(self.source, self.output)
        self.assertFalse(self.output.exists())

    def test_dispatch_failure_and_symlinks_create_no_review(self):
        with patch.object(cli.MatrixDispatch, "exercise", side_effect=AssertionError):
            with self.assertRaises(AssertionError):
                cli.prepare(self.source, self.output)
        ref = self.source / "authority.ref"
        ref.rename(self.root / "ref")
        ref.symlink_to(self.root / "ref")
        with self.assertRaises(OSError):
            cli.prepare(self.source, self.output)
        self.assertFalse(self.output.exists())

    def test_cli_does_not_reflect_credentials_even_with_matching_boundary_digest(self):
        boundary = encode({"profiles": [{"api_key": "sensitive-fixture"}]})
        (self.source / "boundary.json").write_bytes(boundary)
        (self.source / "builds.json").write_bytes(
            encode(dict(self.builds, egress=sha(boundary)))
        )
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                cli.__file__,
                "--inputs",
                str(self.source),
                "--output-root",
                str(self.output),
            ],
            capture_output=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn(b"sensitive-fixture", proc.stdout + proc.stderr)
        self.assertFalse(self.output.exists())
