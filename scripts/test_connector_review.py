"""Exercise the interactive review offline with an isolated home and synthetic bindings."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import connector_audit as audit
from connector_tests.test_dispatch import cases, exchanges
from connector_tests.test_release import fixture, public_trust
from connectors.contract import decode, encode
from connectors.release import Release, inventory, sha
from cryptography.hazmat.primitives.serialization import load_pem_private_key


class ConnectorReview(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("XDG_STATE_HOME", None)
        self.enterContext(redirect_stdout(io.StringIO()))
        self.password = self.enterContext(patch("getpass.getpass", side_effect=[]))
        self.keys = home / ".config/daedalus/connector-release"
        self.work = home / ".local/state/daedalus-co-design/connector-owner-test"
        self.work.mkdir(parents=True, mode=0o700)
        self.bundle = self.work / "bundle"
        self.bundle.mkdir(mode=0o700)
        self.index = self.bundle / "review.json"
        self.signature = self.bundle / "signatures.json"
        self.report = self.work / "tests.md"

        # Only reuse the synthetic inputs. The candidate starts unsigned.
        fixture(home)
        builds, bindings = [
            decode((home / name).read_bytes())
            for name in ("builds.json", "bindings.json")
        ]
        design = audit.DESIGN.read_bytes()
        raw = encode(inventory(design, bindings, builds))
        (self.bundle / "service-connections.md").write_bytes(design)
        (self.bundle / "builds.json").write_bytes(encode(builds))
        (self.bundle / "bindings.json").write_bytes(encode(bindings))
        (self.bundle / "inventory.json").write_bytes(raw)

        lines = [
            "| Row | Mode | Decision | Representative operation | Simulated requests |",
            audit.DIVIDER,
        ]
        self.references = {}
        operations = {row: op for row, op, *_ in cases()}
        for name, decision in audit.decisions(design, raw).items():
            row, mode = name.split(".")
            calls = (
                "No calls"
                if decision == "Deny"
                else " → ".join(method for method, *_ in exchanges(row, None))
            )
            lines.append(
                f"| {row} | {mode} | {decision} | `{operations[row]}` | {calls} |"
            )
            self.references[name] = f"../tests.md#L{len(lines)}"
        self.digests = [sha(design), sha(raw), builds["authority_image"]]
        lines.extend(
            [
                "",
                "## Release checks",
                "",
                f"- Design digest `{self.digests[0]}`",
                f"- Inventory digest `{self.digests[1]}`",
                f"- Image digest `sha256:{self.digests[2]}`",
            ]
        )
        self.report.write_text("\n".join(lines) + "\n")

    def review(self, answers):
        import connector_review

        with patch("builtins.input", side_effect=answers):
            connector_review.review(self.work)

    def test_quitting_and_skipping_never_approve_or_sign(self):
        for answers in (["q"], [""] * 5):
            self.review(answers)
            records = decode(self.index.read_bytes())["records"]
            self.assertEqual(len(records), 44)
            for record in records.values():
                self.assertEqual(record["verdict"], "blocked")
                self.assertIsNone(record.get("owner_review"))
            self.assertFalse(self.signature.exists())
            self.assertFalse((self.keys / "owner.pem").exists())

    def test_only_reviewed_groups_pass_and_can_be_blocked_again(self):
        self.review(["y", "q"])
        self.review(["", "q"])
        index = decode(self.index.read_bytes())
        for name, record in index["records"].items():
            if name.startswith("G"):
                self.assertEqual(record["verdict"], "pass")
                self.assertEqual(record["report"], self.references[name])
                self.assertEqual(record["owner_review"], "#/assessments/GitHub")
            else:
                self.assertEqual(record["verdict"], "blocked")
        self.review(["n", "q"])
        records = decode(self.index.read_bytes())["records"]
        self.assertTrue(
            all(record["verdict"] == "blocked" for record in records.values())
        )
        self.assertFalse(self.signature.exists())

    def test_bad_digests_and_omitted_cases_fail_before_prompting(self):
        report = self.report.read_text()
        row = next(line for line in report.splitlines() if line.startswith("| G1 |"))
        for original, replacement in [
            *((digest, "0" * 64) for digest in self.digests),
            (row, ""),
            ("No calls", "POST"),
            ("github.read_commit", "kubernetes.status"),
            ("github.create_pull_request", "github.unknown"),
        ]:
            with self.subTest(original=original):
                self.report.write_text(report.replace(original, replacement, 1))
                with self.assertRaises(ValueError):
                    self.review([])
                self.assertFalse(self.signature.exists())

    def test_changed_evidence_invalidates_saved_progress(self):
        self.review(["y", "q"])
        self.report.write_text(self.report.read_text() + "\n")
        with self.assertRaises(ValueError):
            self.review([])
        self.assertFalse(self.signature.exists())

    def test_saved_pass_requires_its_owner_assessment(self):
        self.review(["y", "q"])
        progress = decode(self.index.read_bytes())
        progress["assessments"].clear()
        self.index.write_bytes(encode(progress))
        with self.assertRaises(ValueError):
            self.review([])
        self.assertFalse(self.signature.exists())

    def test_do_not_overwrite_edits_or_sign_without_confirmation(self):
        self.review(["yes"] * 5 + ["7", ""])
        self.assertFalse(self.keys.exists())
        self.assertFalse(self.signature.exists())
        edited = self.index.read_bytes() + b"\n"

        def edit_while_open(prompt):
            self.index.write_bytes(edited)
            return "n"

        with self.assertRaises(ValueError):
            self.review(edit_while_open)
        self.assertEqual(self.index.read_bytes(), edited)
        self.assertFalse(self.signature.exists())

    def test_changed_evidence_during_confirmation_prevents_signing(self):
        answers = iter(["y"] * 5 + ["1", "SIGN", "yes"])

        def respond(prompt):
            answer = next(answers)
            if answer == "SIGN":
                self.report.write_text(self.report.read_text() + "\n")
            return answer

        self.password.side_effect = ["temporary fixture passphrase"] * 2
        with self.assertRaises(ValueError):
            self.review(respond)
        self.assertFalse(self.signature.exists())

    def test_owner_can_sign_all_44_decisions_with_an_encrypted_key(self):
        password = "temporary fixture passphrase"
        self.password.side_effect = [password] * 2
        self.review(["y"] * 5 + ["1", "SIGN", "yes"])
        pem = (self.keys / "owner.pem").read_bytes()
        with self.assertRaises(TypeError):
            load_pem_private_key(pem, None)
        owner = load_pem_private_key(pem, password.encode())
        trust = self.keys / "trust.json"
        self.assertEqual(decode(trust.read_bytes()), decode(public_trust(owner)))
        release = Release(self.bundle, trust)
        self.assertEqual(release.version, sha(self.index.read_bytes()))
        index = decode(self.index.read_bytes())
        self.assertEqual(index["report_sha256"], sha(self.report.read_bytes()))
        for name, record in index["records"].items():
            service = audit.CONNECTORS[name[0]]
            self.assertIn(service, index["assessments"])
            self.assertEqual(record["owner_review"], f"#/assessments/{service}")
            self.assertEqual(record["report"], self.references[name])
