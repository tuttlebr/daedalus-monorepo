"""Exercise the interactive review offline with an isolated home and synthetic bindings."""

import io
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import connector_audit as audit
from connector_tests.test_dispatch import cases, exchanges
from connector_tests.test_release import fixture, public_trust
from connectors.contract import Denied, decode, encode
from connectors.release import Release, inventory, sha
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import load_pem_private_key


class ConnectorReview(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(home)))
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("XDG_STATE_HOME", None)
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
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

    def review(self, answers, *, renew=False, resume=False, work=None):
        import connector_review

        with patch("builtins.input", side_effect=answers):
            connector_review.review(work or self.work, renew=renew, resume=resume)

    def test_resume_all_keeps_policy_and_requires_separate_signature(self):
        self.review([""] * 5)
        before = decode(self.index.read_bytes())
        self.assertIn("--resume", self.output.getvalue())
        self.review(["ALL", ""], resume=True)
        saved = decode(self.index.read_bytes())
        self.assertEqual(saved["expires"], 0)
        self.assertFalse(self.signature.exists())
        self.assertFalse(self.keys.exists())
        self.assertEqual(len(saved["records"]), 44)
        for name, record in saved["records"].items():
            service = audit.CONNECTORS[name[0]]
            self.assertEqual(record["verdict"], "pass")
            self.assertEqual(record["decision"], before["records"][name]["decision"])
            self.assertEqual(record["report"], self.references[name])
            self.assertIn(name, saved["assessments"][service]["records"])
        self.password.side_effect = ["disposable review test"] * 2
        self.review(["7", "SIGN", "yes"], resume=True)
        Release(self.bundle, self.keys / "trust.json")
        signed = self.index.read_bytes()
        with self.assertRaisesRegex(ValueError, "--renew"):
            self.review([], resume=True)
        self.assertEqual(signed, self.index.read_bytes())

    def test_resume_enter_never_accepts_or_silently_overrides_a_block(self):
        self.review(["y", "n", "q"])
        before = self.index.read_bytes()
        self.review(["", "q"], resume=True)
        self.assertEqual(before, self.index.read_bytes())
        self.assertIn("previous block for Kubernetes", self.output.getvalue())
        self.review(["all", "1", ""], resume=True)
        after = decode(self.index.read_bytes())
        self.assertEqual(
            after["assessments"]["GitHub"], decode(before)["assessments"]["GitHub"]
        )
        self.assertEqual(after["assessments"]["Kubernetes"]["verdict"], "pass")
        self.assertFalse(self.signature.exists())

    def test_resume_validates_evidence_and_saves_all_or_nothing(self):
        with self.assertRaisesRegex(ValueError, "No saved review"):
            self.review([], resume=True)
        self.review(["q"])
        before = self.index.read_bytes()

        def edit_report(prompt):
            self.report.write_bytes(self.report.read_bytes() + b"\n")
            return "ALL"

        with self.assertRaisesRegex(ValueError, "changed during"):
            self.review(edit_report, resume=True)
        with self.assertRaisesRegex(ValueError, "evidence changed"):
            self.review([], resume=True)
        self.assertEqual(before, self.index.read_bytes())
        self.assertFalse(self.signature.exists())

    def signed_source(self):
        self.password.side_effect = ["temporary fixture passphrase"] * 2
        self.review(["y"] * 5 + ["1", "SIGN", "yes"])

    def siblings(self):
        return set(self.work.parent.glob("connector-owner-*")) - {self.work}

    def test_renewal_copies_only_release_inputs_and_resumes_separately(self):
        self.signed_source()
        for path, data in (
            ("inputs/boundary.json", "egress"),
            ("authority/authority.ref", f"registry.test/a@sha256:{self.digests[2]}\n"),
            ("inputs/clients.json", "ignored"),
            ("authority/owner.pem", "ignored"),
            ("bundle/roles.json", "ignored"),
        ):
            file = self.work / path
            file.parent.mkdir(exist_ok=True)
            file.write_text(data)
        before = {p: p.read_bytes() for p in self.work.rglob("*") if p.is_file()}
        self.review(["", "q"], renew=True)
        (new,) = self.siblings()
        self.assertIn(str(new), self.output.getvalue())
        self.assertIn("Signed expiry in UTC", self.output.getvalue())
        expected = {
            "bundle/service-connections.md",
            "bundle/inventory.json",
            "bundle/builds.json",
            "bundle/bindings.json",
            "tests.md",
            "inputs/boundary.json",
            "authority/authority.ref",
        }
        self.assertEqual(
            {str(p.relative_to(new)) for p in new.rglob("*") if p.is_file()},
            expected | {"bundle/review.json"},
        )
        for name in expected:
            self.assertEqual((new / name).read_bytes(), before[self.work / name])
            self.assertEqual((new / name).stat().st_mode & 0o777, 0o400)
        index = new / "bundle/review.json"
        draft = decode(index.read_bytes())
        self.assertEqual(draft["expires"], 0)
        self.assertEqual(draft["assessments"], {})
        self.assertTrue(
            all(
                r["verdict"] == "blocked" and r["owner_review"] is None
                for r in draft["records"].values()
            )
        )
        self.review(["y", "q"], work=new)
        self.assertEqual(set(decode(index.read_bytes())["assessments"]), {"GitHub"})
        self.review(["", "q"], renew=True)
        self.assertEqual(len(self.siblings()), 2)
        for path, data in before.items():
            self.assertEqual(path.read_bytes(), data)

    def test_expired_review_can_be_extended_only_with_explicit_confirmation(self):
        self.signed_source()
        previous = decode(self.index.read_bytes())
        now = previous["expires"] + 10
        self.password.side_effect = ["temporary fixture passphrase"]
        with patch.object(time, "time", return_value=now):
            with self.assertRaises(Denied):
                self.review([])
            self.review(["e", "4", "SIGN"], renew=True)
            (new,) = self.siblings()
            self.review([], work=new)
            current = decode((new / "bundle/review.json").read_bytes())
            self.assertEqual(current["expires"], now + 4 * 86400)
            self.assertEqual(current["assessments"], previous["assessments"])
            self.assertEqual(current["records"], previous["records"])
            with self.assertRaises(Denied):
                self.review([])

    def test_renew_rejects_unsigned_changed_or_unverified_sources(self):
        self.review(["q"])
        with self.assertRaisesRegex(ValueError, "Only signed"):
            self.review([], renew=True)
        self.signed_source()
        self.review([])
        self.review(["q"], renew=True)
        for file in (self.index, self.report, self.bundle / "inventory.json"):
            with self.subTest(file=file):
                data = file.read_bytes()
                file.write_bytes(data + b"\n")
                with self.assertRaises((InvalidSignature, ValueError)):
                    self.review([], renew=True)
                file.write_bytes(data)
        for name in ("inputs/boundary.json", "authority/authority.ref"):
            file = self.work / name
            file.parent.mkdir()
            file.write_text("changed")
            with self.assertRaises(ValueError):
                self.review([], renew=True)
            file.unlink()
        self.assertFalse(self.siblings())

    def test_renew_can_select_a_future_calendar_date_without_signing(self):
        self.signed_source()
        self.review(
            ["e", "0", "2001-01-01", "2040-02-30", "2040-02-29", ""], renew=True
        )
        (new,) = self.siblings()
        draft = decode((new / "bundle/review.json").read_bytes())
        self.assertEqual(
            draft["expires"], int(datetime(2040, 2, 29, tzinfo=UTC).timestamp())
        )
        self.assertFalse((new / "bundle/signatures.json").exists())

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
