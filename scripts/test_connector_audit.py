"""Keep the checked-in ceiling and private review coverage in sync."""

import json
import time
import unittest

import connector_audit as audit


class ConnectorAudit(unittest.TestCase):
    def setUp(self):
        self.design = audit.DESIGN.read_bytes()
        self.rows = audit.matrix(self.design.decode())
        self.inventory = {
            "builds": {"worker": audit.sha(b"synthetic build")},
            "policy_sha256": audit.sha(b"synthetic policy"),
            "connectors": {
                name: {
                    key: audit.sha(f"{name}/{key}".encode())
                    for key in (
                        "manifest_sha256",
                        "schema_sha256",
                        "destinations_sha256",
                        "scopes_sha256",
                    )
                }
                for name in ("GitHub", "Kubernetes", "Sandbox", "Context", "Hindsight")
            },
        }
        self.bundle = json.dumps(self.inventory).encode()
        self.index = {
            "expires": int(time.time()) + 600,
            "design_sha256": audit.sha(self.design),
            "bundle_sha256": audit.sha(self.bundle),
            "records": {
                f"{key}.{mode}": {
                    "decision": pair[i],
                    "verdict": "pass",
                    "owner_review": "service",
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

    def test_template_has_no_approvals_and_matches_every_decision(self):
        template = audit.template(self.design, self.bundle)
        self.assertEqual(template["expires"], 0)
        for field in ("design_sha256", "bundle_sha256"):
            self.assertEqual(template[field], self.index[field])
        self.assertEqual(template["records"].keys(), self.index["records"].keys())
        for name, record in template["records"].items():
            self.assertEqual(
                record,
                {
                    "decision": self.index["records"][name]["decision"],
                    "verdict": "blocked",
                    "report": None,
                    "owner_review": None,
                },
            )
        with self.assertRaises(ValueError):
            audit.check(self.design, self.bundle, template)
        with self.assertRaises(ValueError):
            audit.template(self.design, b"{}")

    def test_require_unexpired_owner_review(self):
        for expiry in (None, 1, True, "9999999999", time.time() + 600):
            with self.assertRaises(ValueError):
                audit.check(self.design, self.bundle, dict(self.index, expires=expiry))
        del self.index["expires"]
        with self.assertRaises(ValueError):
            audit.check(self.design, self.bundle, self.index)

    def test_cannot_shrink_the_review_by_editing_the_table_and_index_together(self):
        def omit(prefix):
            return b"\n".join(
                line for line in self.design.splitlines() if not line.startswith(prefix)
            )

        for doc, removed in (
            (omit(b"| S"), "S"),
            (self.design.replace(b"\n| H4 |", b"\n | H4 |"), "H4"),
            (self.design.replace(audit.DIVIDER.encode(), b""), "G1"),
            (self.design.replace(b"## Draft approval matrix", b"## Other"), ""),
            (self.design + b"\n## Draft approval matrix\n", ""),
        ):
            records = {
                key: record
                for key, record in self.index["records"].items()
                if not removed or not key.startswith(removed)
            }
            evidence = dict(self.index, design_sha256=audit.sha(doc), records=records)
            with self.assertRaises(ValueError):
                audit.check(doc, self.bundle, evidence)

    def test_cannot_expand_unattended_grants_with_a_matching_index(self):
        doc = self.design.replace(b"| Ask | Deny |", b"| Ask | Grant |", 1)
        self.index["design_sha256"] = audit.sha(doc)
        self.index["records"]["G2.unattended"]["decision"] = "Grant"
        with self.assertRaises(ValueError):
            audit.check(doc, self.bundle, self.index)

    def test_reject_incomplete_inventory_even_with_matching_hash(self):
        def reject(bundle):
            self.index["bundle_sha256"] = audit.sha(bundle)
            with self.assertRaises(ValueError):
                audit.check(self.design, bundle, self.index)

        for bundle in (
            b"",
            b"{}",
            b"[]",
            b"not JSON",
            b'{"builds":{},' + self.bundle[1:],
        ):
            reject(bundle)
        for field, bad in [
            ("policy_sha256", "absent"),
            ("builds", {}),
            ("builds", {"worker": "latest"}),
            ("connectors", None),
        ]:
            reject(json.dumps({**self.inventory, field: bad}).encode())
        connectors = self.inventory["connectors"]
        for name in list(connectors):
            revisions = connectors.pop(name)
            reject(json.dumps(self.inventory).encode())
            connectors[name] = revisions
            for key in revisions:
                value, revisions[key] = revisions[key], "TBD"
                reject(json.dumps(self.inventory).encode())
                revisions[key] = value

    def test_reject_omissions_and_unresolved_findings_in_either_mode(self):
        records = self.index["records"]
        for key in list(records):
            record = records.pop(key)
            with self.assertRaises(ValueError):
                audit.check(self.design, self.bundle, self.index)
            for field, bad in [
                ("verdict", "blocked"),
                ("decision", "unknown"),
                ("owner_review", None),
                ("owner_review", " Pending "),
                ("owner_review", "placeholder"),
                ("report", ""),
                ("report", " TODO "),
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
