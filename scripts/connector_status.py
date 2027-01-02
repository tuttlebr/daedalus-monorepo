"""Read the signed K1 Deployment status once, or recover its outstanding receipt."""

import argparse
import fcntl
import os
import re
import secrets
import stat
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "submodules/daedalus-agent")
)

from connectors.catalog import describe
from connectors.contract import Denied, decode, encode, require
from connectors.release import Release, sha

NAMESPACE = "daedalus"
ACCOUNT = "daedalus-connector-k1"
TARGET = "daedalus-backend-default"
SELECTOR = "app.kubernetes.io/name=daedalus-connector-authority-k1"
OPERATION = "kubernetes.status"

# This fixed command may appear in Kubernetes audit logs. Only stdin carries
# the expected Pod UID and the authenticated, newline-delimited socket frame.
RELAY = """
import os, socket, sys
if sys.stdin.buffer.readline().strip() != os.environ["POD_UID"].encode():
    sys.exit(1)
with socket.socket(socket.AF_UNIX) as sock:
    sock.settimeout(60)
    sock.connect("/runtime/private/authority.sock")
    sock.sendall(sys.stdin.buffer.readline())
    sys.stdout.buffer.write(sock.makefile("rb").readline(65536))
"""


def kubectl(*args, data=b""):
    return subprocess.check_output(
        ["kubectl", "--request-timeout=65s", *args],
        input=data,
        stderr=subprocess.DEVNULL,
        timeout=75,
    )


def private(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid())
    require(not info.st_mode & 0o077)
    return path.read_bytes()


def status(work, trust, context, directory, *, bundle=None):
    if bundle is None and (work / "current").exists():
        bundle = Path(private(work / "current").decode()) / "bundle"
    release = Release(bundle or work / "bundle", trust)
    (binding,) = release.bindings.values()
    require(binding["operation"] == OPERATION)
    require(binding["account"] == f"system:serviceaccount:{NAMESPACE}:{ACCOUNT}")
    owner, scope = binding["owner"], binding["scope"]

    def kube(*args, namespace=NAMESPACE, data=b""):
        return kubectl(
            f"--context={context}", f"--namespace={namespace}", *args, data=data
        )

    require(context and kube("config", "current-context").decode().strip() == context)
    service = decode(
        kube("get", "service", "kubernetes", "-o", "json", namespace="default")
    )["spec"]
    require(any(port["port"] == 443 for port in service["ports"]))
    require(
        binding["peer"]
        == {
            "host": "kubernetes.default.svc",
            "address": service["clusterIP"],
            "port": 443,
        }
    )

    def deployment():
        # Fetch only the status fields needed to corroborate the receipt.
        fields = (
            "metadata.uid metadata.deletionTimestamp metadata.generation "
            "status.observedGeneration spec.replicas status.readyReplicas "
            "status.availableReplicas status.updatedReplicas"
        )
        query = '{"|"}'.join("{." + name + "}" for name in fields.split())
        raw = kube("get", "deployment.apps", TARGET, "-o", "jsonpath=" + query)
        uid, deleting, generation, observed, replicas, ready, available, updated = (
            raw.decode().split("|")
        )
        require(uid and not deleting and generation and replicas)
        expected = {
            "owner": owner,
            "cluster": "site-kubernetes",
            "namespace": NAMESPACE,
        }
        require(scope == dict(expected, deployment=TARGET, uid=uid))
        return {
            "ready": int(ready or 0),
            "replicas": int(replicas),
            "available": int(available or 0),
            "updated": int(updated or 0),
            "observed": generation == observed,
        }

    def credential(name, uid):
        request = (
            "create",
            "token",
            ACCOUNT,
            "--duration=10m",
            "--bound-object-kind=Pod",
            f"--bound-object-name={name}",
            f"--bound-object-uid={uid}",
        )
        return kube(*request).decode().strip(), int(time.time()) + 540

    def compare(result):
        actual = deployment()
        require(result["uid"] == scope["uid"])
        require(all(result[key] == value for key, value in actual.items()))
        return actual

    deployment()
    return read_once(work, directory, release, kube, "k1", {}, credential, compare)


def read_once(work, directory, release, kube, code, args, credential, compare):
    """Operate a single read-only authority, or recover its outstanding ticket."""
    (binding,) = release.bindings.values()
    require({"k1": OPERATION, "g1": "github.read_commit"}[code] == binding["operation"])
    owner, scope = binding["owner"], binding["scope"]
    target = {"operation": binding["operation"], "resource": binding["resource"]}
    review = (release.directory / "review.json").read_bytes()
    inventory = (release.directory / "inventory.json").read_bytes()
    require(sha(review) == release.version)
    require(sha(inventory) == decode(review)["bundle_sha256"])
    image = "@sha256:" + decode(inventory)["builds"]["authority_image"]

    def pod():
        selector = f"app.kubernetes.io/name=daedalus-connector-authority-{code}"
        (item,) = decode(kube("get", "pods", "-l", selector, "-o", "json"))["items"]
        meta, spec, state = item["metadata"], item["spec"], item["status"]
        require(not meta.get("deletionTimestamp") and state["phase"] == "Running")
        conditions = {c["type"]: c["status"] for c in state["conditions"]}
        require(conditions.get("Ready") == "True")
        digest = meta["annotations"]["daedalus.ai/connector-review-sha256"]
        require(digest == release.version)
        require(spec["serviceAccountName"] == f"daedalus-connector-{code}")
        require(spec["automountServiceAccountToken"] is False)
        (authority,) = [c for c in spec["containers"] if c["name"] == "authority"]
        require(authority["image"].endswith(image))
        return meta["name"], meta["uid"]

    name, uid = pod()
    tokens = {
        role: private(work / "callers" / f"{role}.token").decode().strip()
        for role in ("host", "enrollment")
    }
    require(
        len(set(tokens.values())) == 2
        and all(re.fullmatch(r"[!-~]{43,128}", t) for t in tokens.values())
    )

    def call(action, **params):
        require(pod() == (name, uid))
        role = "enrollment" if action in ("connect", "disconnect") else "host"
        frame = {
            "token": tokens[role],
            "owner": owner,
            "action": action,
            "params": params,
        }
        data = uid.encode() + b"\n" + encode(frame) + b"\n"
        command = ("exec", "-i", name, "-c", "authority", "--", "python", "-c", RELAY)
        reply = decode(kube(*command, data=data))
        require(reply["ok"] is True)
        return reply["value"]

    path = work / f"{code}-ticket.json"
    sent = None
    if path.exists():
        # Never replace a connection or issue another proposal while recovering.
        saved = decode(private(path))
        require(saved["release"] == release.version)
        ticket = saved["ticket"]
    else:
        require(not path.is_symlink() and call("catalog") == {"operations": []})
        bearer, expires = credential(name, uid)
        try:
            result = call("connect", **target, credential=bearer, expires=expires)
            require(result["connected"] is True)
            expected = describe(**target, decision="Allow", scope=scope)
            require(call("catalog") == {"operations": [expected]})
            proposal = call(
                "propose",
                **target,
                args=args,
                run=secrets.token_hex(16),
                conversation=secrets.token_hex(16),
            )
            ticket = proposal["ticket"]
            require(
                proposal["state"] == "ready"
                and re.fullmatch(r"[A-Za-z0-9_-]{43}", ticket)
            )
            release.current()
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as file:
                file.write(encode({"ticket": ticket, "release": release.version}))
                file.flush()
                os.fsync(file.fileno())
            os.fsync(directory)
        except Exception:
            call("disconnect", **target)
            raise
        try:
            sent = call("dispatch", ticket=ticket)
        except (Denied, ValueError, OSError, subprocess.SubprocessError):
            # A lost response must never cause another dispatch.
            pass

    result = call("receipt", ticket=ticket)
    require(result["state"] == "completed")
    try:
        require(sent is None or sent == result)
        actual = compare(result["result"])
    finally:
        require(call("disconnect", **target)["connected"] is False)
        path.unlink()
        os.fsync(directory)
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--trust", type=Path, required=True)
    parser.add_argument("--context", required=True)
    args = parser.parse_args()
    directory = os.open(args.work, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        require(info.st_uid == os.geteuid() and not info.st_mode & 0o077)
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = status(args.work, args.trust, args.context, directory)
        print(encode(result).decode())
    finally:
        os.close(directory)


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt):  # noqa: BLE001 - Never echo private frames or provider replies.
        sys.exit(
            "K1 status unverified. Inspect the private ticket and authority audit before retrying."
        )
