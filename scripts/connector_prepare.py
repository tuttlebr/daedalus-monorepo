"""Build a private, unsigned connector review from four explicit input files."""

import argparse
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "submodules/daedalus-agent")
)
sys.path.insert(0, str(Path(__file__).resolve().parent))

import connector_audit as audit
import connector_review as review
from connector_tests.test_dispatch import EXPECTED, MatrixDispatch, cases
from connectors import knowledge, sandbox
from connectors.contract import Request, decode, encode, identifier, require
from connectors.policy import ADAPTERS, classify
from connectors.release import inventory, sha


def metadata(value):
    """Reject credential fields and recognizable credentials before writing a copy."""
    if isinstance(value, dict):
        for name, item in value.items():
            require(
                not re.fullmatch(
                    r"(?:access|refresh|client|auth|service)?(?:token|secret|credentials?|password)"
                    r"|authorization|bearer|passwd|privatekey|apikey|accesskey|cookie|kubeconfig",
                    re.sub(r"[-_ ]", "", name.casefold()),
                )
            )
            metadata(name)
            metadata(item)
    elif isinstance(value, list):
        for item in value:
            metadata(item)
    elif isinstance(value, str):
        require(not knowledge._SENSITIVE.search(value))


def publication(binding, row):
    """Check closed publication profiles without requesting scripts or file contents."""
    scope = binding["scope"]
    op = binding["operation"].split(".")[1]
    keys = {"owner", "profile", "run"}
    if row == "S3":
        keys.update(("conversation", "path", "size", "checked_sha256"))
        require(scope["profile"] == "chat-publication-v1")
        sandbox._path(scope["path"])
        sandbox._number(scope["size"], sandbox._FILE)
    else:
        keys.update(("rule", "revision", "renderer", "attempt", "source_grants"))
        grants = scope["source_grants"]
        require(type(grants) is list and 1 <= len(grants) <= 128)
        require(len({identifier(g) for g in grants}) == len(grants))
        if scope["attempt"] not in ("$run", "$verified"):
            identifier(scope["attempt"])
        profile = "commands" if op in ("writer", "collect") else "report-publication-v1"
        if binding["peer"] == {"local": "run-document"}:
            profile = "run-document"
        require(scope["profile"] == profile)
        if op == "render":
            require(scope["renderer"] == "briefing-v1")
        else:
            require(scope["renderer"] == "custom-html-v1")
            keys.update(("writer_sha256", "max_seconds"))
            sandbox._number(scope["max_seconds"], 120)
        if op in ("render", "deliver"):
            keys.add("validated_sha256")
        if op in ("collect", "deliver"):
            keys.add("writer_receipt")
        if op == "deliver":
            keys.add("collector_receipt")
    require(scope.keys() == keys)
    for key in keys:
        value = scope[key]
        if key.endswith("_sha256"):
            if key != "validated_sha256" or value != "$verified":
                require(re.fullmatch("[0-9a-f]{64}", value))
        if key.endswith("_receipt") and value != "$verified":
            require(value.keys() == {"workspace", "requestId", "sha256"})
            identifier(value["requestId"])
            for digest in ("workspace", "sha256"):
                require(re.fullmatch("[0-9a-f]{64}", value[digest]))


def check_scope(binding, examples):
    """Probe the adapter's own scope validator using local placeholder arguments."""
    op, source = binding["operation"], binding["scope"]
    row = classify(op)
    require(source["owner"] == binding["owner"])
    scope = source.copy()
    if row.startswith("S"):
        if scope["run"] == "$run":
            scope["run"] = "probe"
        if scope.get("conversation") == "$conversation":
            scope["conversation"] = "probe"
    unattended = row in ("K5", "H4", "H5", "S5") or (row == "S1" and "rule" in scope)
    req = Request(
        binding["owner"],
        scope.get("run", "probe"),
        "" if unattended else scope.get("conversation", "probe"),
        scope["rule"] if unattended else "",
        scope["revision"] if unattended else "",
        "unattended" if unattended else "interactive",
        op,
        binding["resource"],
        {},
    )
    req.check()
    if row in ("S3", "S5"):
        publication(binding, row)
        return

    args = req.args
    args.update({key: scope.get(key, value) for key, value in examples[row].items()})
    if op == "github.create_branch":
        del args["files"]
    if op == "github.push_files":
        require(scope["paths"])
        for path in scope["paths"]:
            args["files"] = {path: "probe"}
            ADAPTERS[op].validate(req, scope)
        return
    if row == "K3":
        args.update(rollback_replicas=scope["minimum"], replicas=scope["minimum"] + 1)
    if row == "C3":
        require(scope["uploads"])
        for upload, digest in scope["uploads"].items():
            args.update(upload_id=upload, sha256=digest)
            ADAPTERS[op].validate(req, scope)
        return
    if row in ("S1", "S2"):
        args.clear()
        if op == "sandbox.execute":
            program = scope["program"]
            file = {"path": sandbox._PROGRAMS[program][-1], "content": "probe"}
            args.update(program=program, files=[file], timeoutSeconds=1)
        elif op == "sandbox.check":
            args.update(source="probe")
        elif op == "sandbox.status":
            args.update(runId=scope["runId"])
        elif op in ("sandbox.create", "sandbox.write", "sandbox.submit"):
            args.update(idempotencyKey="probe")
            if op != "sandbox.create":
                args.update(
                    {key: scope[key] for key in ("sessionId", "generation", "path")}
                )
                if op == "sandbox.write":
                    args.update(text="probe")
                else:
                    args.update(timeoutSeconds=1)
    ADAPTERS[op].validate(req, scope)


def report(draft, image):
    rows = []

    class RecordedDispatch(MatrixDispatch):
        def exercise(self, directory, row, mode, expected, op, args, scope, transport):
            super().exercise(directory, row, mode, expected, op, args, scope, transport)
            methods = (
                " → ".join(c.args[1] for c in transport.call_args_list) or "No calls"
            )
            rows.append(f"| {row} | {mode} | {expected} | `{op}` | {methods} |")

    RecordedDispatch("test_all_matrix_decisions_and_outbound_calls").debug()
    lines = [
        "# Connector matrix test results",
        "",
        "The offline suite exercised 44 decisions with synthetic bindings and a simulated provider. "
        "Review the actual accounts, deployment constraints and scopes separately.",
        "",
        "| Row | Mode | Decision | Representative operation | Simulated requests |",
        audit.DIVIDER,
        *sorted(rows),
        "",
        "## Release checks",
        "",
        f"- Design digest `{draft['design_sha256']}`",
        f"- Inventory digest `{draft['bundle_sha256']}`",
        f"- Image digest `sha256:{image}`",
    ]
    raw = ("\n".join(lines) + "\n").encode()
    review.evidence(raw, draft, image)
    draft["report_sha256"] = sha(raw)
    return raw


def prepare(inputs: Path, output_root: Path | None = None) -> Path:
    def read(name):
        fd = os.open(
            name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory
        )
        with os.fdopen(fd, "rb") as file:
            require(stat.S_ISREG(os.fstat(fd).st_mode))
            return file.read()

    design = audit.DESIGN.read_bytes()
    require(audit.matrix(design.decode()) == EXPECTED)
    directory = os.open(inputs, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o077)
        profiles, artifacts = read("bindings.json"), read("builds.json")
        boundary, reference = read("boundary.json"), read("authority.ref")
    finally:
        os.close(directory)
    bindings, builds = decode(profiles), decode(artifacts)
    raw = encode(inventory(design, bindings, builds))
    require(sha(boundary) == builds["egress"])
    config = decode(boundary)
    require(type(config) is dict and config)
    require(
        re.fullmatch(
            r"[A-Za-z0-9._-]+(?::[0-9]+)?(?:/[A-Za-z0-9._-]+)+"
            r"(?::[A-Za-z0-9._-]+)?@sha256:" + builds["authority_image"],
            reference.decode().strip(),
        )
    )
    metadata([bindings, config, reference.decode()])
    examples = {row: args for row, _, args, _ in cases()}
    for binding in bindings:
        check_scope(binding, examples)
    draft = audit.template(design, raw)
    evidence = report(draft, builds["authority_image"])
    files = {
        "bundle/service-connections.md": design,
        "bundle/bindings.json": profiles,
        "bundle/builds.json": artifacts,
        "bundle/inventory.json": raw,
        "bundle/review.json": review.encode(draft),
        "inputs/boundary.json": boundary,
        "authority/authority.ref": reference,
        "tests.md": evidence,
    }
    if output_root is None:
        state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
        output_root = state / "daedalus-co-design"
    output_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="connector-owner-", dir=output_root))
    try:
        for name, data in files.items():
            path = work / name
            path.parent.mkdir(mode=0o700, exist_ok=True)
            review.write_new(path, data)
    except BaseException:
        shutil.rmtree(work)
        raise
    return work


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args()
    try:
        print(prepare(args.inputs, args.output_root))
    except (Exception, KeyboardInterrupt):
        sys.exit(
            "Candidate preparation failed. Check private inputs and offline matrix tests."
        )
