"""Check review coverage offline. This command cannot grant access or deploy."""

import argparse
import hashlib
import json
import re
import sys
import time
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
# Keep an independent ceiling. A document edit and a matching index alone
# must never remove a required review or expand the approved decision set.
CEILING = {
    key: pair
    for pair, keys in {
        ("Allow", "Grant"): "G1 K1 S1 C1 H1",
        ("Ask", "Deny"): "G2 K2 K3 S2 S3 C3 H2",
        ("Deny", "Deny"): "G3 K4 S4 C4 H3",
        ("Deny", "Grant"): "K5 S5 H4 H5",
        ("Allow", "Deny"): "C2",
    }.items()
    for key in keys.split()
}
HEADER = "| ID | Connector | Action and maximum scope | Interactive | Unattended |"
DIVIDER = "| --- | --- | --- | --- | --- |"
REVISIONS = {"manifest_sha256", "schema_sha256", "destinations_sha256", "scopes_sha256"}


def matrix(text):
    rows = {}
    lines = text.splitlines()
    start, end = "## Draft approval matrix", "### Preserve unattended workflows"
    if any(lines.count(marker) != 1 for marker in (start, HEADER, end)):
        raise ValueError("Missing or ambiguous approval table")
    section = lines[lines.index(start) + 1 : lines.index(end)]
    offset = section.index(HEADER)
    table = "\n".join(section[offset:]).rstrip().splitlines()
    if any("|" in line for line in section[:offset]) or table[1:2] != [DIVIDER]:
        raise ValueError("Malformed approval table")
    for line in table[2:]:
        if not line.startswith("|") or not line.endswith("|") or line.count("|") != 6:
            raise ValueError("Malformed matrix row")
        key, owner, scope, interactive, unattended = (
            s.strip() for s in line[1:-1].split("|")
        )
        if (
            key not in CEILING
            or CONNECTORS[key[0]] != owner
            or not scope
            or key in rows
        ):
            raise ValueError("Invalid or repeated connector ID")
        if CEILING[key] != (interactive, unattended):
            raise ValueError(f"Invalid decision for {key}")
        rows[key] = (interactive, unattended)
    if rows.keys() != CEILING.keys():
        raise ValueError("Incomplete approval table")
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


def check_inventory(bundle):
    """Bind review to builds, policy and all five sets of connector controls."""

    def digest(value):
        return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)

    inventory = json.loads(bundle, object_pairs_hook=unique)
    if not isinstance(inventory, dict) or not digest(inventory.get("policy_sha256")):
        raise ValueError("Missing policy digest")
    builds = inventory.get("builds")
    if (
        not isinstance(builds, dict)
        or not builds
        or not all(name.strip() and digest(value) for name, value in builds.items())
    ):
        raise ValueError("Missing or invalid build digests")
    connectors = inventory.get("connectors")
    if not isinstance(connectors, dict) or connectors.keys() != set(
        CONNECTORS.values()
    ):
        raise ValueError("Inventory must cover every connector")
    for name, revisions in connectors.items():
        if not isinstance(revisions, dict) or not all(
            digest(revisions.get(key)) for key in REVISIONS
        ):
            raise ValueError(f"Incomplete revisions for {name}")


def decisions(design, bundle):
    rows = matrix(design.decode())
    check_inventory(bundle)
    return {
        f"{key}.{mode}": pair[i]
        for key, pair in rows.items()
        for i, mode in enumerate(MODES)
    }


def template(design, bundle):
    """Start an unsigned review with every decision blocked."""
    return {
        "design_sha256": sha(design),
        "bundle_sha256": sha(bundle),
        "expires": 0,
        "records": {
            name: {
                "decision": decision,
                "verdict": "blocked",
                "owner_review": None,
                "report": None,
            }
            for name, decision in decisions(design, bundle).items()
        },
    }


def check(design, bundle, evidence):
    """Compare a candidate bundle with the owner's private review index."""
    if evidence.get("design_sha256") != sha(design) or evidence.get(
        "bundle_sha256"
    ) != sha(bundle):
        raise ValueError("Design or release bundle changed")
    required = decisions(design, bundle)
    records = evidence.get("records")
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
        for field in ("owner_review", "report"):
            ref = record.get(field)
            if not isinstance(ref, str) or ref.strip().casefold() in {
                "",
                "absent",
                "blocked",
                "none",
                "null",
                "n/a",
                "pending",
                "placeholder",
                "tbd",
                "todo",
            }:
                raise ValueError(f"Missing {field} for {name}")
    if type(evidence.get("expires")) is not int or evidence["expires"] <= time.time():
        raise ValueError("Set a future review expiry in whole Unix seconds")
    return len(required)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="immutable release inventory")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("index", type=Path, nargs="?", help="private owner review")
    action.add_argument(
        "--template", action="store_true", help="print an unsigned review template"
    )
    args = parser.parse_args()
    try:
        design, bundle = DESIGN.read_bytes(), args.bundle.read_bytes()
        if args.template:
            print(json.dumps(template(design, bundle), indent=2))
            return 0
        evidence = json.loads(args.index.read_bytes(), object_pairs_hook=unique)
        if not isinstance(evidence, dict):
            raise TypeError("Missing review index")
        count = check(design, bundle, evidence)
    except (TypeError, ValueError, OSError) as error:
        print(f"Connector review incomplete. {error}", file=sys.stderr)
        return 1
    print(
        f"Matched {count} decisions. Verify the evidence and owner signature separately."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
