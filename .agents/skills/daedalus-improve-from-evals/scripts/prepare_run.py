#!/usr/bin/env python3
"""Freeze the local evaluation and find prior runs without contacting the app."""

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
from run_pairs import parse_pairs  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
ARCHIVE = Path(".artifacts/daedalus-co-design")
DATASET = "daedalus-agent-eval.csv"
EXPORT = "daedalus-agent-eval-results.csv"


def ledger_links(archive):
    """Read local evidence links in reverse ledger order. Never run linked files."""
    ledger = archive / "ledger.md"
    if not ledger.is_file():
        return
    links = re.findall(r"\]\(([^)\s#]+\.md)(?:#[^)]*)?\)", ledger.read_text())
    seen = set()
    for name in reversed(links):
        path = (archive / name).resolve()
        if path.is_relative_to(archive) and path.is_file() and path not in seen:
            yield path
            seen.add(path)


def saved_runs(archive):
    for report in ledger_links(archive):
        for folder in (report.parent / "inputs", report.parent):
            frozen = (folder / "frozen.csv").resolve()
            if frozen.is_relative_to(archive) and frozen.is_file():
                yield report, frozen
                break


def exported_value(value, field):
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return value
    return parsed[field] if isinstance(parsed, dict) and field in parsed else value


def export_matches(path, pairs):
    """A judge export contains actual answers in 'output'. Never use it as a key."""
    if not path.is_file():
        return None
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = csv.DictReader(stream, strict=True)
            return [
                (
                    exported_value(r["input"], "question"),
                    exported_value(r["reference_output"], "output"),
                )
                for r in rows
            ] == pairs
    except (csv.Error, KeyError, TypeError, UnicodeError):
        return False


def prepare(root, dataset=None):
    archive = (root / ARCHIVE).resolve()
    runs = list(saved_runs(archive))
    if dataset is None:
        dataset = root / DATASET
        if not dataset.exists():
            if not runs:
                raise ValueError("no local pairs or ledger-linked frozen CSV found")
            dataset = runs[0][1]
    raw = sys.stdin.buffer.read() if dataset == Path("-") else dataset.read_bytes()
    pairs, digest = parse_pairs(raw)
    reports = [
        str(report.relative_to(archive))
        for report, frozen in runs
        if frozen.read_bytes() == raw
    ]
    release = next(
        (
            str(path.relative_to(archive))
            for path in ledger_links(archive)
            if path.name == "release.md"
        ),
        None,
    )
    info = {
        "cases": len(pairs),
        "sha256": digest,
        "matching_reports_newest_first": reports,
        "latest_release_to_check": release,
        "judge_export_matches_in_order": export_matches(root / EXPORT, pairs),
    }
    archive.mkdir(parents=True, exist_ok=True, mode=0o700)
    work = Path(tempfile.mkdtemp(prefix="eval-", dir=archive))
    inputs = work / "inputs"
    inputs.mkdir(mode=0o700)
    for path, data in (
        (inputs / "frozen.csv", raw),
        (work / "discovery.json", json.dumps(info, indent=2).encode()),
    ):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(data)
    return work


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv", type=Path, nargs="?", help="override saved pairs, or - for stdin"
    )
    args = parser.parse_args()
    try:
        print(prepare(ROOT, args.csv))
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
