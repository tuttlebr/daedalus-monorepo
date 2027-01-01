"""Check review coverage offline. This command cannot grant access or deploy."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DESIGN = Path(__file__).resolve().parents[1] / "docs/service-connections.md"
CONNECTORS = {
    "G": "GitHub",
    "K": "Kubernetes",
    "S": "Sandbox",
    "C": "Context",
    "H": "Hindsight",
}
MODES = ("interactive", "unattended")
DECISIONS = ({"Allow", "Ask", "Deny"}, {"Grant", "Deny"})


def matrix(text):
    rows = {}
    table = text.split("## Draft approval matrix\n", 1)[-1].split("\n### ", 1)[0]
    lines = [line for line in table.splitlines() if line.startswith("|")]
    if (
        len(lines) < 3
        or lines[0]
        != "| ID | Connector | Action and maximum scope | Interactive | Unattended |"
    ):
        raise ValueError("Missing approval table")
    for line in lines[2:]:
        fields = [s.strip() for s in line.split("|")]
        if len(fields) != 7 or fields[0] or fields[-1]:
            raise ValueError("Malformed matrix row")
        _, key, owner, scope, interactive, unattended, _ = fields
        if not (
            re.fullmatch("[GKSCH][1-9][0-9]*", key)
            and CONNECTORS[key[0]] == owner
            and scope
            and key not in rows
        ):
            raise ValueError("Invalid or repeated connector ID")
        if interactive not in DECISIONS[0] or unattended not in DECISIONS[1]:
            raise ValueError(f"Invalid decision for {key}")
        rows[key] = (interactive, unattended)
    return rows


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate JSON key")
        result[name] = value
    return result


def check(design, bundle, evidence):
    """Compare a candidate bundle and review index supplied by a trusted reviewer."""
    rows = matrix(design.decode())
    if evidence.get("design_sha256") != sha(design) or evidence.get(
        "bundle_sha256"
    ) != sha(bundle):
        raise ValueError("Design or release bundle changed")
    records = evidence.get("records")
    required = {
        f"{key}.{mode}": pair[i]
        for key, pair in rows.items()
        for i, mode in enumerate(MODES)
    }
    if not isinstance(records, dict) or set(records) != required.keys():
        raise ValueError("Review must cover every ID and mode exactly once")
    for name, decision in required.items():
        record = records[name]
        if (
            not isinstance(record, dict)
            or record.get("decision") != decision
            or record.get("verdict") != "pass"
        ):
            raise ValueError(f"Missing or mismatched verdict for {name}")
        for field in ("owner_review", "security_review", "report"):
            if not isinstance(record.get(field), str) or not record[field].strip():
                raise ValueError(f"Missing {field} for {name}")
        if record["owner_review"].strip() == record["security_review"].strip():
            raise ValueError(f"Independent review missing for {name}")
    return len(required)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="immutable release inventory")
    parser.add_argument("index", type=Path, help="trusted private review index")
    args = parser.parse_args()
    try:
        design, bundle = DESIGN.read_bytes(), args.bundle.read_bytes()
        if not bundle.strip():
            raise ValueError("Empty release inventory")
        evidence = json.loads(args.index.read_bytes(), object_pairs_hook=unique)
        if not isinstance(evidence, dict):
            raise TypeError("Missing review index")
        count = check(design, bundle, evidence)
    except (TypeError, ValueError, OSError) as error:
        print(f"Connector review incomplete. {error}", file=sys.stderr)
        return 1
    print(
        f"Matched {count} decisions. Verify reviewer identities and evidence separately."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
