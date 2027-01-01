"""Keep the checked-in ceiling and private review coverage in sync."""

import json
import unittest

import connector_audit as audit


class ConnectorAudit(unittest.TestCase):
    def setUp(self):
        self.design = audit.DESIGN.read_bytes()
        self.rows = audit.matrix(self.design.decode())
        self.bundle = b"synthetic release inventory"
        self.index = {
            "design_sha256": audit.sha(self.design),
            "bundle_sha256": audit.sha(self.bundle),
            "records": {
                f"{key}.{mode}": {
                    "decision": pair[i],
                    "verdict": "pass",
                    "owner_review": "service",
                    "security_review": "reviewer",
                    "report": "synthetic",
                }
                for key, pair in self.rows.items()
                for i, mode in enumerate(audit.MODES)
            },
        }

    def test_policy_ceiling(self):
        # Explicitly review any change in coverage, especially unattended writes.
        expected = {}
        for pair, ids in {
            ("Allow", "Grant"): "G1 K1 S1 C1 H1",
            ("Ask", "Deny"): "G2 K2 K3 S2 S3 C3 H2",
            ("Deny", "Deny"): "G3 K4 S4 C4 H3",
            ("Deny", "Grant"): "K5 S5 H4 H5",
            ("Allow", "Deny"): "C2",
        }.items():
            expected.update(dict.fromkeys(ids.split(), pair))
        self.assertEqual(self.rows, expected)
        self.assertEqual(audit.check(self.design, self.bundle, self.index), 44)

    def test_reject_stale_design_or_release(self):
        for doc, bundle in [
            (self.design + b"\n", self.bundle),
            (self.design, b"other"),
        ]:
            with self.assertRaises(ValueError):
                audit.check(doc, bundle, self.index)

    def test_reject_omissions_and_unresolved_findings_in_either_mode(self):
        records = self.index["records"]
        for key in list(records):
            record = records.pop(key)
            with self.assertRaises(ValueError):
                audit.check(self.design, self.bundle, self.index)
            for field, bad in [
                ("verdict", "blocked"),
                ("decision", "unknown"),
                ("security_review", "service"),
                ("report", ""),
            ]:
                records[key] = {**record, field: bad}
                with self.assertRaises(ValueError):
                    audit.check(self.design, self.bundle, self.index)
            records[key] = record

    def test_reject_ambiguous_evidence_and_unsafe_decisions(self):
        with self.assertRaises(ValueError):
            json.loads(
                '{"verdict":"blocked","verdict":"pass"}', object_pairs_hook=audit.unique
            )
        for bad in ("| G1 |", "| H3 |"):
            with self.assertRaises(ValueError):
                audit.matrix(self.design.decode().replace("| H4 |", bad))
        with self.assertRaises(ValueError):
            audit.matrix(
                self.design.decode().replace("| Ask | Deny |", "| Ask | Allow |")
            )
