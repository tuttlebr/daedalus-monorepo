"""Guide the release owner through an offline connector review."""

import argparse
import base64
import getpass
import json
import os
import re
import sys
import tempfile
import textwrap
import time
from datetime import UTC, datetime
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

# Import the checked-out policy, even when launched outside the repository.
SCRIPTS = Path(__file__).resolve().parent
sys.path[:0] = [str(SCRIPTS), str(SCRIPTS.parent / "submodules/daedalus-agent")]

import connector_audit as audit
from connectors.contract import Denied, decode
from connectors.policy import ADAPTERS, classify
from connectors.release import Release, _owner_bytes, check_reviews, inventory


def require(condition, message):
    if not condition:
        raise ValueError(message)


def evidence(report, draft, image):
    """Match the generated dispatch table to this exact release, including denials."""
    lines = report.decode().splitlines()
    for label, expected in (
        ("Design", draft["design_sha256"]),
        ("Inventory", draft["bundle_sha256"]),
        ("Image", "sha256:" + image),
    ):
        prefix = f"- {label} digest "
        require(
            [s for s in lines if s.startswith(prefix)] == [f"{prefix}`{expected}`"],
            f"{label} digest in tests.md does not match this release.",
        )
    results = {}
    for number, line in enumerate(lines, 1):
        if not line.startswith("| ") or line.startswith(("| Row |", "| ---")):
            continue
        row, mode, decision, operation, calls = (
            cell.strip() for cell in line.strip("|").split("|")
        )
        name = f"{row}.{mode}"
        operation = operation.strip("`")
        entry = draft["records"].get(name)
        require(
            entry
            and name not in results
            and decision == entry["decision"]
            and re.fullmatch(r"[a-z]+\.[a-z_0-9]+", operation)
            and operation.startswith(audit.CONNECTORS[row[0]].lower() + ".")
            and operation in ADAPTERS
            and classify(operation) == row
            and (
                calls == "No calls"
                if decision == "Deny"
                else re.fullmatch(
                    r"(GET|POST|PUT|PATCH|DELETE)( → (GET|POST|PUT|PATCH|DELETE))*",
                    calls,
                )
            ),
            f"Unexpected test result in tests.md at line {number}.",
        )
        results[name] = (operation, calls)
        entry["report"] = f"../tests.md#L{number}"
    require(
        results.keys() == draft["records"].keys(), "Incomplete evidence in tests.md."
    )
    return results


def write_new(path, data):
    # Publish only complete files and never replace a key or existing signature.
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(data)
        tmp.flush()
        os.link(tmp.name, path)


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def owner_value(raw):
    return {"owner": base64.b64encode(raw).decode("ascii")}


def signing_key(trust):
    key = trust.with_name("owner.pem")
    if key.exists():
        require(trust.is_file(), "Restore the registered trust.json before signing.")
        require(
            not key.is_symlink() and not key.stat().st_mode & 0o077,
            "Use a private owner.pem file with owner-only permissions.",
        )
        try:
            private = serialization.load_pem_private_key(
                key.read_bytes(), getpass.getpass("Owner key passphrase > ").encode()
            )
        except (ValueError, TypeError) as error:
            raise ValueError("Could not unlock the encrypted owner key.") from error
        require(isinstance(private, Ed25519PrivateKey), "Expected an Ed25519 key.")
    else:
        require(not trust.exists(), "Restore the private key that matches trust.json.")
        print(f"No owner key found at {key}.")
        if (
            input("Create a new encrypted owner key here? [yes/N] > ").strip().lower()
            != "yes"
        ):
            return None
        password = getpass.getpass("New owner key passphrase > ")
        require(
            password and password == getpass.getpass("Repeat passphrase > "),
            "Enter matching, nonempty passphrases.",
        )
        private = Ed25519PrivateKey.generate()
        key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_new(
            key,
            private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.BestAvailableEncryption(password.encode()),
            ),
        )
        print(
            "Keep a protected backup of owner.pem. Only trust.json goes to the service."
        )
    public = owner_value(
        private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
    )
    if not trust.exists():
        write_new(trust, encode(public))
    require(
        decode(trust.read_bytes()) == public, "Signing key does not match trust.json."
    )
    return private


def restore_review(saved, draft):
    """Accept an untouched template or progress recorded against this report."""
    existing = decode(saved)
    require(
        all(existing.get(k) == draft[k] for k in ("design_sha256", "bundle_sha256"))
        and existing["records"].keys() == draft["records"].keys(),
        "Saved review is for a different release.",
    )
    require(
        existing.get("report_sha256", draft["report_sha256"]) == draft["report_sha256"],
        "Test evidence changed. Review the new report in a fresh candidate directory.",
    )
    for name, record in existing["records"].items():
        expected = draft["records"][name]
        require(
            record["decision"] == expected["decision"]
            and record.get("report") in (None, expected["report"]),
            f"Existing review has a different decision or report for {name}.",
        )
        if record.get("owner_review") is not None or record.get("verdict") != "blocked":
            service = audit.CONNECTORS[name[0]]
            assessment = existing.get("assessments", {}).get(service, {})
            require(
                "report_sha256" in existing
                and record.get("report") == expected["report"]
                and record.get("owner_review") == f"#/assessments/{service}"
                and record["verdict"] in ("pass", "blocked")
                and assessment.get("verdict") == record["verdict"]
                and name in assessment.get("records", []),
                f"Cannot resume {name} without its matching owner assessment.",
            )
        record["report"] = expected["report"]
    existing["report_sha256"] = draft["report_sha256"]
    return existing


def show_group(service, group, scopes, results):
    accepted = sum(r["verdict"] == "pass" for r in group.values())
    print(f"\n{service}   {accepted}/{len(group)} passed")
    for name, item in group.items():
        row, mode = name.split(".")
        op, calls = results[name]
        if mode == "interactive":
            print(
                textwrap.fill(
                    f"{row}  {scopes[row]}", width=84, subsequent_indent="    "
                )
            )
        print(f"    {mode:12} {item['decision']:5}  {op}  {calls}")


def prompt_group(group):
    while True:
        choice = (
            input(
                f"Accept these {len(group)} results? [y] pass, [n] block, [Enter] keep, [q] quit > "
            )
            .strip()
            .lower()
        )
        if choice in ("y", "n", "", "q"):
            return choice
        if choice in ("yes", "no", "quit"):
            return choice[0]
        print("Use y, n, Enter or q.")


def record_verdict(draft, service, group, verdict):
    draft["assessments"][service] = {
        "reviewed_utc": datetime.now(UTC).isoformat(),
        "verdict": verdict,
        "records": list(group),
    }
    for item in group.values():
        item.update(verdict=verdict, owner_review=f"#/assessments/{service}")


def prompt_all(draft, groups, scopes, results):
    for service, group in groups.items():
        show_group(service, group, scopes, results)
    blocked = [
        service
        for service, group in groups.items()
        if any(
            r["verdict"] == "blocked" and r.get("owner_review") for r in group.values()
        )
    ]
    if blocked:
        print("ALL will replace your previous block for " + ", ".join(blocked) + ".")
    print("\nAccepting the test results keeps every Deny rule in force.")
    while True:
        choice = (
            input(
                "Type ALL to accept all 44 results, r to review by connector, or q to quit > "
            )
            .strip()
            .lower()
        )
        if choice in ("all", "r", "q"):
            return choice
        print("No change. Type ALL, r or q.")


def renewal(work, snapshot, draft, trust, builds):
    """Verify the historical evidence without treating it as a live release."""
    bundle = work / "bundle"
    require(
        (bundle / "signatures.json").is_file(),
        "Only signed candidates can be renewed. Resume the unsigned review instead.",
    )
    signed = (bundle / "review.json").read_bytes()
    public = Ed25519PublicKey.from_public_bytes(_owner_bytes(trust, 32))
    public.verify(_owner_bytes(bundle / "signatures.json", 64), signed)
    previous = decode(signed)
    check_reviews(
        previous,
        snapshot[bundle / "service-connections.md"],
        snapshot[bundle / "inventory.json"],
    )
    require(
        previous.get("report_sha256") == draft["report_sha256"],
        "The signed review must cover this exact report.",
    )
    expires = previous["expires"]
    require(
        type(expires) is int
        and 0 < expires < datetime.max.replace(tzinfo=UTC).timestamp(),
        "Invalid expiry.",
    )

    # Copy only verified release inputs. Never walk the source directory.
    for path in (work / "inputs/boundary.json", work / "authority/authority.ref"):
        if path.exists():
            require(path.is_file() and path.resolve() == path, "Use regular inputs.")
            data = path.read_bytes()
            if path.name == "boundary.json":
                matches = audit.sha(data) == builds["egress"]
            else:
                matches = re.fullmatch(
                    r"[A-Za-z0-9._:/-]+@sha256:" + builds["authority_image"],
                    data.decode().strip(),
                )
            require(matches, f"{path.name} does not match the signed builds.")
            snapshot[path] = data

    print(f"Signed expiry in UTC  {datetime.fromtimestamp(expires, UTC)}")
    while True:
        choice = (
            input(
                "Start a fresh review [Enter], keep all verified verdicts and edit "
                "expiry only [e], or quit [q] > "
            )
            .strip()
            .lower()
        )
        if choice in ("", "e", "q"):
            break
    if choice == "q":
        return None
    if choice == "e":
        # Require the same evidence references and recorded owner assessments.
        prior = restore_review(signed, draft)
        draft["assessments"] = {}
        for prefix, service in audit.CONNECTORS.items():
            names = [name for name in draft["records"] if name.startswith(prefix)]
            reviewed = datetime.fromisoformat(
                prior["assessments"][service]["reviewed_utc"]
            )
            draft["assessments"][service] = {
                "reviewed_utc": reviewed.isoformat(),
                "verdict": "pass",
                "records": names,
            }
            for name in names:
                draft["records"][name].update(
                    verdict="pass", owner_review=f"#/assessments/{service}"
                )
    target = Path(tempfile.mkdtemp(prefix="connector-owner-", dir=work.parent))
    # Publish tests.md last so candidate discovery cannot pick a partial copy.
    for path, data in sorted(
        snapshot.items(), key=lambda item: item[0].name == "tests.md"
    ):
        copy = target / path.relative_to(work)
        copy.parent.mkdir(mode=0o700, exist_ok=True)
        write_new(copy, data)
        copy.chmod(0o400)
    print(f"New unsigned candidate  {target}")
    return target


def prompt_expiry():
    while True:
        value = input(
            "Lifetime in days or expiry YYYY-MM-DD at 00:00 UTC "
            "(Enter to save without signing) > "
        ).strip()
        if not value:
            return None
        try:
            if re.fullmatch(r"[0-9]+", value):
                expires = int(time.time()) + int(value) * 86400
            else:
                date = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)
                expires = int(date.timestamp())
            if time.time() < expires < datetime.max.replace(tzinfo=UTC).timestamp():
                return expires
        except ValueError:
            pass
        print("Use a positive whole number of days or a future date.")


def review(work: Path, *, renew=False, resume=False):
    work = work.resolve()
    bundle = work / "bundle"
    if resume:
        require(not renew, "Choose either --resume or --renew.")
        require(
            not (bundle / "signatures.json").exists(),
            "This release is signed. Use --renew to revise it.",
        )
        require((bundle / "review.json").is_file(), "No saved review to resume.")
    trust = Path.home() / ".config/daedalus/connector-release/trust.json"
    report = work / "tests.md"
    snapshot = {
        p: p.read_bytes()
        for p in (
            report,
            bundle / "inventory.json",
            bundle / "service-connections.md",
            bundle / "bindings.json",
            bundle / "builds.json",
        )
    }
    design = snapshot[bundle / "service-connections.md"]
    raw = snapshot[bundle / "inventory.json"]
    bindings = decode(snapshot[bundle / "bindings.json"])
    builds = decode(snapshot[bundle / "builds.json"])
    require(
        design == audit.DESIGN.read_bytes(), "Check out the reviewed design revision."
    )
    require(
        decode(raw) == inventory(design, bindings, builds),
        "The inventory does not match the bindings, builds or Agent checkout.",
    )
    draft = audit.template(design, raw)
    results = evidence(snapshot[report], draft, builds["authority_image"])
    draft["report_sha256"] = audit.sha(snapshot[report])
    print(f"Reviewing {work}\nEvidence from {report} (simulated provider requests)")
    print(f"Inventory SHA-256  {draft['bundle_sha256']}")
    print(f"Bindings in this release ({len(bindings)})")
    for binding in bindings:
        print(json.dumps(binding, indent=2, sort_keys=True))
    print(
        "Only the listed bindings are in scope. You will review all five connector policies."
    )
    print(
        "Allow permits a scoped call. Ask requires approval. Grant requires a saved grant."
    )
    print("A passing Deny means no dispatch. This review does not grant a job access.")
    if renew:
        target = renewal(work, snapshot, draft, trust, builds)
        if target is None:
            return
        snapshot = {target / p.relative_to(work): data for p, data in snapshot.items()}
        work = target
        bundle = work / "bundle"
    path = bundle / "review.json"
    signatures = bundle / "signatures.json"
    if signatures.exists():
        verified = Release(bundle, trust)
        signed = decode(path.read_bytes())
        require(
            signed.get("report_sha256", draft["report_sha256"])
            == draft["report_sha256"],
            "The signed review references a different report.",
        )
        print(f"Verified signed review {verified.version}. No changes made.")
        return

    require(
        not path.is_symlink() and not (bundle / ".review.json.swp").exists(),
        "Close the review editor and use a regular review.json file.",
    )
    saved = path.read_bytes() if path.exists() else None
    if saved is not None:
        draft = restore_review(saved, draft)

    def unchanged():
        require(
            not signatures.exists()
            and not path.is_symlink()
            and (path.read_bytes() if path.exists() else None) == saved
            and all(file.read_bytes() == data for file, data in snapshot.items()),
            "Review or evidence changed during this session. Stopping without signing.",
        )

    def save():
        nonlocal saved
        data = encode(draft)
        if data == saved:
            unchanged()
            return
        with tempfile.NamedTemporaryFile(dir=bundle, delete=False) as tmp:
            try:
                tmp.write(data)
                tmp.flush()
                unchanged()
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        saved = data

    expiry_only = renew and bool(draft.get("assessments"))
    draft.setdefault("assessments", {})
    if not resume:
        save()
    print(f"Progress saves in {path}")
    scopes = {}
    for line in design.decode().splitlines():
        if line.startswith("| "):
            cols = [s.strip() for s in line.strip("|").split("|")]
            if cols[0] in audit.CEILING:
                scopes[cols[0]] = cols[2]
    groups = {
        service: {
            name: item
            for name, item in draft["records"].items()
            if name.startswith(prefix)
        }
        for prefix, service in audit.CONNECTORS.items()
    }
    if resume and any(r["verdict"] != "pass" for r in draft["records"].values()):
        mode = prompt_all(draft, groups, scopes, results)
        if mode == "q":
            print("Review unchanged. Nothing signed.")
            return
    else:
        mode = "expiry" if expiry_only or resume else "r"
    if mode == "all":
        for service, group in groups.items():
            if any(item["verdict"] != "pass" for item in group.values()):
                record_verdict(draft, service, group, "pass")
        save()
        print("All 44 results accepted and saved.")
    elif mode == "r":
        for service, group in groups.items():
            show_group(service, group, scopes, results)
            choice = prompt_group(group)
            if choice == "q":
                print("Saved unsigned progress. Run again with --resume.")
                return
            if choice:
                record_verdict(
                    draft, service, group, "pass" if choice == "y" else "blocked"
                )
                save()

    blocked = sum(r["verdict"] != "pass" for r in draft["records"].values())
    if blocked:
        print(
            f"{blocked} decisions remain blocked. Nothing signed. "
            "To accept all results, run ./scripts/review-connectors.sh --resume and type ALL."
        )
        return
    expires = prompt_expiry()
    if expires is None:
        return
    draft["expires"] = expires
    audit.check(design, raw, draft)
    save()
    print(
        f"44 decisions passed. Expires {datetime.fromtimestamp(draft['expires'], UTC)}."
    )
    print(f"Review SHA-256  {audit.sha(saved)}")
    if (
        input(
            "Type SIGN to sign this release offline, or Enter to finish unsigned > "
        ).strip()
        != "SIGN"
    ):
        return
    unchanged()
    private = signing_key(trust)
    if private is None:
        return
    unchanged()
    signature = encode(owner_value(private.sign(saved)))
    # Exercise the real verifier before publishing a signature.
    with tempfile.TemporaryDirectory(dir=work) as temp:
        staging = Path(temp)
        for file, data in snapshot.items():
            if file.parent == bundle:
                (staging / file.name).write_bytes(data)
        (staging / path.name).write_bytes(saved)
        (staging / signatures.name).write_bytes(signature)
        Release(staging, trust)
    unchanged()
    write_new(signatures, signature)
    print(
        f"Signed and verified {Release(bundle, trust).version}. No deployment started."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--renew", action="store_true")
    options.add_argument("--resume", action="store_true")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        review(args.directory, renew=args.renew, resume=args.resume)
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped. Run again to resume.")
    except (InvalidSignature, Denied, KeyError, TypeError, AttributeError):
        sys.exit(
            "Release validation failed. Check the candidate files and trusted owner key."
        )
    except (OSError, ValueError) as error:
        sys.exit(f"Review stopped. {error}")
