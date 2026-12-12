"""Offline checks for the default evaluation and its private evidence."""

import csv
import io
import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from prepare_run import ARCHIVE, DATASET, EXPORT, prepare


class PreparationTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.archive = self.root / ARCHIVE
        self.archive.mkdir(parents=True)
        self.ledger = self.archive / "ledger.md"
        self.source = self.root / DATASET
        self.data = b'\xef\xbb\xbfquestion,output\r\n"First,\nitem",One\r\nNext,Two\r\n'

    def save_report(self, name, data, folder="."):
        base = self.archive / name
        (base / folder).mkdir(parents=True)
        (base / folder / "frozen.csv").write_bytes(data)
        (base / "report.md").touch()
        with self.ledger.open("a") as stream:
            stream.write(f"[Earlier evaluation]({name}/report.md)\n")

    def test_default_snapshot_and_full_digest_match(self):
        self.source.write_bytes(self.data)
        self.save_report("first", self.data)
        self.save_report("changed", self.data.replace(b"One", b"Two"))
        self.save_report("same", self.data, "inputs")
        (self.archive / "deployment").mkdir()
        (self.archive / "deployment/release.md").touch()
        with self.ledger.open("a") as stream:
            stream.write("[Rollout](deployment/release.md)\n")
        first = prepare(self.root)
        second = prepare(self.root)
        self.assertNotEqual(first, second)
        self.assertEqual(stat.S_IMODE(first.stat().st_mode), 0o700)
        frozen = first / "inputs/frozen.csv"
        self.assertEqual(stat.S_IMODE(frozen.stat().st_mode), 0o600)
        self.assertEqual(frozen.read_bytes(), self.data)
        info = json.loads((first / "discovery.json").read_text())
        self.assertEqual(info["cases"], 2)
        self.assertEqual(
            info["matching_reports_newest_first"],
            ["same/report.md", "first/report.md"],
        )
        self.assertEqual(info["latest_release_to_check"], "deployment/release.md")
        self.assertIsNone(info["judge_export_matches_in_order"])
        self.assertNotIn("One", json.dumps(info))

    def test_absent_root_uses_last_local_run_but_explicit_input_wins(self):
        self.save_report("older", self.data)
        next_data = b"question,output\nC,D\n"
        self.save_report("later", next_data, "inputs")
        other = self.root / "other.csv"
        other.write_bytes(self.data)
        with self.ledger.open("a") as stream:
            stream.write("[External](https://invalid.test/report.md)\n")
            stream.write("[Missing](not-here/report.md)\n")
        work = prepare(self.root)
        self.assertEqual((work / "inputs/frozen.csv").read_bytes(), next_data)
        self.source.write_bytes(next_data)
        work = prepare(self.root, other)
        self.assertEqual((work / "inputs/frozen.csv").read_bytes(), self.data)

    def test_export_actual_answers_are_never_used_as_references(self):
        self.source.write_bytes(self.data)
        export = self.root / EXPORT
        with export.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["input", "reference_output", "output"])
            writer.writerow(
                [json.dumps({"question": "First,\nitem"}), '{"output":"One"}', "bad"]
            )
            writer.writerow(["Next", "Two", "bad"])
        work = prepare(self.root)
        info = json.loads((work / "discovery.json").read_text())
        self.assertTrue(info["judge_export_matches_in_order"])
        export.write_text("input,reference_output,output\nNext,Else,Two\n")
        work = prepare(self.root)
        info = json.loads((work / "discovery.json").read_text())
        self.assertFalse(info["judge_export_matches_in_order"])

    def test_stdin_takes_precedence_without_a_ledger(self):
        self.source.write_text("question,output\nOther,Answer\n")
        with patch("sys.stdin", io.TextIOWrapper(io.BytesIO(self.data))):
            work = prepare(self.root, Path("-"))
        self.assertEqual((work / "inputs/frozen.csv").read_bytes(), self.data)
        info = json.loads((work / "discovery.json").read_text())
        self.assertEqual(info["matching_reports_newest_first"], [])
        self.assertIsNone(info["latest_release_to_check"])

    def test_discovery_stays_inside_the_private_archive(self):
        self.save_report("valid", self.data)
        (self.root / "report.md").touch()
        (self.root / "frozen.csv").write_text("question,output\nOther,Answer\n")
        linked = self.archive / "linked"
        linked.mkdir()
        (linked / "report.md").touch()
        (linked / "frozen.csv").symlink_to(self.root / "frozen.csv")
        with self.ledger.open("a") as stream:
            stream.write("[Outside](../../report.md)\n")
            stream.write("[Symlink](linked/report.md)\n")
        work = prepare(self.root)
        self.assertEqual((work / "inputs/frozen.csv").read_bytes(), self.data)

    def test_do_not_fall_back_to_an_export_or_silently_skip_bad_input(self):
        (self.root / EXPORT).write_text("input,reference_output,output\nA,B,C\n")
        with self.assertRaisesRegex(ValueError, "no local pairs"):
            prepare(self.root)
        self.save_report("earlier", self.data)
        self.source.write_text("question,output\nA,\n")
        with self.assertRaisesRegex(ValueError, "nonempty"):
            prepare(self.root)


if __name__ == "__main__":
    unittest.main()
