"""Verify and reconcile the owner-signed connector releases from the monorepo."""

import argparse
import os
import secrets
import sys
import tempfile
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import connector_g1 as github
import connector_review as review
import connector_rotation as rotation
import connector_status as status
from connector_cluster import (
    K1,
    NAMESPACE,
    OPERATIONS,
    Candidate,
    Cluster,
    directory,
    locked,
    replace,
)
from connectors.contract import decode, encode, require
from connectors.release import sha

CONFIG = Path.home() / ".config/daedalus/connector-release"
ROOT = (
    Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    / "daedalus-co-design"
)
TRUST = CONFIG / "trust.json"


def signed(root):
    """Find the last signed review per chart. Never fall back past an invalid signature."""
    latest = {}
    files = root.glob("connector-owner-*/bundle/signatures.json")
    for path in sorted(files, key=lambda f: f.stat().st_mtime_ns):
        (binding,) = decode(status.private(path.with_name("bindings.json")))
        code = OPERATIONS[binding["operation"]]
        latest[code] = path.parents[1]
    return latest


def select(root, state, action, explicit):
    if explicit:
        work = Path(explicit).expanduser().resolve()
        directories = [work]
    else:
        latest = signed(root)
        pending = state / "pending"
        if pending.exists():
            draft = Path(status.private(pending).decode())
            require(draft.parent == root and draft.name.startswith("connector-owner-"))
            if not (draft / "bundle/signatures.json").exists():
                if action == "deploy":
                    latest["g1"] = draft
                else:
                    print(
                        "GitHub has a pending unsigned review. Checking signed releases only."
                    )
        directories = [latest[code] for code in ("k1", "g1") if code in latest]
    require(directories)
    for work in directories:
        if not (work / "bundle/signatures.json").exists():
            if action != "deploy" or not (sys.stdin.isatty() and sys.stdout.isatty()):
                raise SystemExit(
                    "Unsigned review. Run make deploy in a terminal to sign locally."
                )
            review.review(work, resume=True)
            if not (work / "bundle/signatures.json").is_file():
                raise SystemExit("Review saved. Nothing deployed.")
    return [Candidate(work, TRUST) for work in directories]


def clients(cluster, plan, state, *, apply, initial):
    """Provision two private callers and the database key only on first install."""
    registry = state / "clients.json"
    folder = state / "callers"
    location = state / "store-location"
    if not registry.exists() and initial:
        require(not location.exists() and not folder.exists())
        if not apply:
            return
        folder.mkdir(mode=0o700)
        tokens, entries = rotation.callers(plan.owner)
        for role, token in tokens.items():
            review.write_new(folder / f"{role}.token", token.encode())
        keydir = state / "store"
        keydir.mkdir(mode=0o700)
        review.write_new(keydir / "key", secrets.token_bytes(32))
        review.write_new(location, str(keydir).encode())
        review.write_new(registry, encode(entries))

    entries = decode(status.private(registry))
    require(len(entries) == 2)
    for role in ("host", "enrollment"):
        token = status.private(directory(folder) / f"{role}.token").strip()
        entry = entries[sha(token)]
        require(entry == dict(role=role, owner=plan.owner, expires=entry["expires"]))
        require(entry["expires"] > time.time() + 180)
    keydir = directory(Path(status.private(location).decode().strip()))
    key = status.private(keydir / "key")
    require(len(key) == 32)
    registry_ok = cluster.write_object(
        "Secret",
        plan.name + "-clients",
        {"clients.json": status.private(registry)},
        apply=initial and apply,
        immutable=False,
    )
    key_ok = cluster.write_object(
        "Secret", plan.name + "-store", {"key": key}, apply=initial and apply
    )
    require((registry_ok and key_ok) or (initial and not apply))


def claim(cluster, plan, *, apply, initial):
    desired = yaml.safe_load((K1 / "claim.yaml").read_bytes())
    name = plan.name + "-state"
    desired["metadata"] = dict(name=name, namespace=NAMESPACE)
    item = cluster.get("pvc", name)
    if item is None:
        require(initial)
        if apply:
            cluster.kube("create", "-f", "-", "-o", "name", data=encode(desired))
        return
    require(not item["metadata"].get("deletionTimestamp"))
    require(item["spec"]["storageClassName"] == desired["spec"]["storageClassName"])
    require(item["spec"]["accessModes"] == ["ReadWriteOnce"])
    require(initial or item["status"]["phase"] == "Bound")


def backup(cluster, plan, state, pod, revision):
    target = Path(tempfile.mkdtemp(prefix=f"before-{revision}-", dir=state))
    for what in ("values", "manifest"):
        data = cluster.helm("get", what, plan.name)
        review.write_new(target / (what + ".yaml"), data)
    if pod:
        review.write_new(target / "journal.db", cluster.journal(pod, backup=True))
    print(
        f"{plan.code.upper()} saved Helm revision {revision} and recovery files in {target}.",
        flush=True,
    )


def check_mounts(cluster, plan, *, apply, installed):
    for (kind, name), files in plan.objects.items():
        found = cluster.write_object(
            kind,
            name,
            files,
            apply=apply and not installed,
            immutable="registry.json" not in files,
        )
        require(found or (not installed and not apply))


def read(cluster, plan, state, fd):
    if plan.code == "k1":
        result = status.status(
            state, TRUST, cluster.context, fd, bundle=plan.path / "bundle"
        )
        print(
            f"K1 confirmed {result['ready']}/{result['replicas']} backend replicas ready."
        )
    else:
        result = github.read(plan, cluster, state, fd)
        print(
            f"G1 confirmed {result['oid'][:12]} (+{result['additions']} −{result['deletions']})."
        )


def apply_release(cluster, plan, state, fd, action):
    tag = plan.code.upper()
    apply = action == "deploy"
    recovery = action == "connector-status"
    ticket = state / (plan.code + "-ticket.json")
    marker = state / "current"
    prior = status.private(marker) if marker.exists() else None
    if os.path.lexists(ticket) and not recovery:
        raise SystemExit(
            f"{tag} has an outstanding ticket. Run make connector-status before deploying."
        )
    revision, previous = cluster.live(plan.name)
    current = previous == plan.values
    running = previous.get("enabled") is True
    initial = not running
    if recovery:
        require(current)
    print(
        f"{tag} verified 44 decisions for {plan.version[:12]}. Checking Helm revision {revision}.",
        flush=True,
    )
    pod = None
    if revision:
        if running:
            require(previous["image"] == plan.image)
            pod = cluster.authority(plan, previous["reviewSha256"])
            if not recovery:
                cluster.journal(pod)
        if current or plan.code == "k1":
            cluster.boundary(plan)
        if current:
            cluster.workloads(plan)
    if initial and not (state / "clients.json").exists():
        for kind, suffix in (
            ("pvc", "state"),
            ("secret", "store"),
            ("secret", "clients"),
        ):
            require(cluster.get(kind, plan.name + "-" + suffix) is None)
    claim(cluster, plan, apply=False, initial=initial)
    if apply and running:
        rotation.rotate(cluster, plan, state, active=running, current=current)
    clients(cluster, plan, state, apply=False, initial=initial)
    if plan.code == "g1":
        require(github.credentials(plan, state, create=False) or not current)
    check_mounts(cluster, plan, apply=False, installed=current)
    if action == "deploy-check":
        print(
            f"{tag} preflight passed. "
            + ("Already deployed." if current else "Update available.")
        )
        return
    if current and not recovery:
        print(f"{tag} already deployed. Helm revision unchanged.")
        replace(state / "current", str(plan.path).encode())
        return

    if not current:
        require(apply)
        if revision:
            backup(cluster, plan, state, pod, revision)
        plan.release.current()
        require(cluster.live(plan.name) == (revision, previous))
        settings = dict(plan.values, enabled=False)
        if initial and previous != settings:
            cluster.helm(
                "upgrade" if revision else "install",
                plan.name,
                str(plan.chart),
                "-f",
                "-",
                "--atomic",
                "--timeout=3m",
                data=encode(settings),
            )
            revision, previous = cluster.live(plan.name)
            require(previous == settings)
        if initial:
            cluster.boundary(plan)
        clients(cluster, plan, state, apply=True, initial=initial)
        claim(cluster, plan, apply=True, initial=initial)
        if plan.code == "g1":
            github.credentials(plan, state, create=True)
        check_mounts(cluster, plan, apply=True, installed=False)
        plan.release.current()
        require(cluster.live(plan.name) == (revision, previous))
        print(f"{tag} upgrading the isolated connector release.", flush=True)
        cluster.helm(
            "upgrade",
            plan.name,
            str(plan.chart),
            "-f",
            "-",
            "--atomic",
            "--wait",
            "--timeout=3m",
            data=encode(plan.values),
        )

    try:
        live, values = cluster.live(plan.name)
        require(values == plan.values)
        cluster.boundary(plan)
        cluster.workloads(plan)
        pod = cluster.authority(plan, plan.version)
        claim(cluster, plan, apply=False, initial=False)
        check_mounts(cluster, plan, apply=False, installed=True)
        if not recovery:
            cluster.journal(pod)
        replace(state / "current", str(plan.path).encode())
        read(cluster, plan, state, fd)
        cluster.journal(pod)
    except BaseException:
        # A lost dispatch response must be reconciled on this exact release.
        # Never roll back a pending ticket or someone else's concurrent change.
        if (
            not current
            and not os.path.lexists(ticket)
            and cluster.live(plan.name) == (revision + 1, plan.values)
        ):
            print(
                f"{tag} verification failed. Restoring Helm revision {revision}.",
                file=sys.stderr,
            )
            cluster.helm("rollback", plan.name, str(revision), "--wait", "--timeout=3m")
            require(cluster.live(plan.name)[1] == previous)
            if running:
                cluster.authority(plan, previous["reviewSha256"])
            if prior is None:
                marker.unlink(missing_ok=True)
            else:
                replace(marker, prior)
        raise
    print(f"{tag} verified Helm revision {live} and a settled journal.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=("deploy", "deploy-check", "connector-status", "prepare-github"),
    )
    action = parser.parse_args().action
    if not (CONFIG / "deployment.json").exists():
        raise SystemExit(
            "Set up the private deployment.json described in docs/service-integration.md."
        )
    config = decode(status.private(directory(CONFIG) / "deployment.json"))
    cluster = Cluster(config["context"])
    state = directory(ROOT) / "connector-g1"
    state.mkdir(mode=0o700, exist_ok=True)
    k1 = Path(config["k1_work"])
    k1.mkdir(mode=0o700, exist_ok=True)
    homes = {"k1": directory(k1), "g1": directory(state)}
    with locked(CONFIG):
        explicit = os.environ.get("CANDIDATE")
        if action == "prepare-github":
            old = state / "pending"
            if (
                old.exists()
                and not (
                    Path(status.private(old).decode()) / "bundle/signatures.json"
                ).exists()
            ):
                raise SystemExit(
                    "There is already a pending GitHub review. Run make deploy to resume it."
                )
            k = Candidate(signed(ROOT)["k1"], TRUST)
            cluster.apps(k)
            cluster.k1(k)
            github.prepare(cluster, k, state, ROOT)
            return
        if action == "connector-status" and not explicit:
            plans = [
                Candidate(Path(status.private(home / "current").decode()), TRUST)
                for home in homes.values()
                if (home / "current").exists()
            ]
            require(plans)
        else:
            plans = select(ROOT, state, action, explicit)
        for plan in plans:
            cluster.apps(plan)
            if plan.code == "k1":
                cluster.k1(plan)
            else:
                github.preflight(plan, state)
        for plan in plans:
            home = homes[plan.code]
            with locked(home) as fd:
                apply_release(cluster, plan, home, fd, action)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        # Provider output and subprocess arguments can contain private metadata.
        trace = exc.__traceback__
        steps = []
        while trace:
            if Path(trace.tb_frame.f_code.co_filename).name.startswith("connector_"):
                steps.append(trace.tb_frame.f_code.co_name)
            trace = trace.tb_next
        sys.exit(
            f"Connector operation stopped during {' / '.join(steps)} ({type(exc).__name__}). "
            "Check the signed inputs, cluster state and any outstanding ticket before retrying."
        )
