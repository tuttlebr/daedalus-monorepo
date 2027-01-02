"""Cluster checks and private release inputs for the connector Helm releases."""

import base64
import fcntl
import os
import re
import stat
import subprocess
import tempfile
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

import connector_audit as audit
import connector_review as review
import connector_status as status
import yaml
from connectors.contract import decode, encode, require
from connectors.release import Release, sha

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = status.NAMESPACE
K1 = ROOT / "submodules/daedalus-agent/helm/connector-k1"
G1 = ROOT / "deploy/connector-g1"
FILES = (
    "review.json",
    "signatures.json",
    "inventory.json",
    "bindings.json",
    "builds.json",
    "service-connections.md",
)
OPERATIONS = {"kubernetes.status": "k1", "github.read_commit": "g1"}
LABEL = "app.kubernetes.io/name"
ANNOTATION = "daedalus.ai/connector-review-sha256"


def directory(path):
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid())
    require(not info.st_mode & 0o077)
    return path


@contextmanager
def locked(path):
    fd = os.open(directory(path), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


def replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


def run(*argv, data=b"", timeout=90):
    return subprocess.check_output(
        argv, input=data, stderr=subprocess.DEVNULL, timeout=timeout
    )


class Candidate:
    """Take one snapshot of exactly the files that may become a release Secret."""

    def __init__(self, work, trust):
        self.path = directory(work)
        bundle = directory(work / "bundle")
        self.files = {name: status.private(bundle / name) for name in FILES}
        self.trust = status.private(trust)
        self.release = Release(bundle, trust)
        require(self.files == {n: status.private(bundle / n) for n in FILES})
        require(self.trust == status.private(trust))
        self.version = self.release.version
        require(sha(self.files["review.json"]) == self.version)
        self.index = decode(self.files["review.json"])
        self.builds = decode(self.files["builds.json"])
        (self.binding,) = self.release.bindings.values()
        self.code = OPERATIONS[self.binding["operation"]]
        self.name = "daedalus-connector-" + self.code
        self.chart = {"k1": K1, "g1": G1}[self.code]
        self.owner = self.binding["owner"]
        design = self.files["service-connections.md"]
        raw = self.files["inventory.json"]
        report = status.private(work / "tests.md")
        require(audit.DESIGN.read_bytes() == design)
        require(audit.check(design, raw, self.index) == 44)
        draft = audit.template(design, raw)
        review.evidence(report, draft, self.builds["authority_image"])
        draft["report_sha256"] = sha(report)
        require(review.restore_review(self.files["review.json"], draft) == self.index)
        self.image = status.private(work / "authority/authority.ref").decode().strip()
        require(
            re.fullmatch(
                r"[a-zA-Z0-9._:/-]+@sha256:" + self.builds["authority_image"],
                self.image,
            )
        )
        boundary = status.private(work / "inputs/boundary.json")
        require(sha(boundary) == self.builds["egress"])
        self.boundary = decode(boundary)
        self.values = dict(enabled=True, image=self.image, reviewSha256=self.version)
        self.objects = {}

    def immutable(self, kind, purpose, files):
        self.objects[(kind, self.name + "-" + purpose + "-" + self.version[:16])] = (
            files
        )

    def mounts(self, ca):
        require(sha(ca) == self.boundary["ca_sha256"])
        self.immutable("Secret", "release", self.files)
        self.immutable("Secret", "trust", {"trust.json": self.trust, "ca.crt": ca})


def effective_permissions(raw, code):
    rows = set()
    for line in raw.decode().splitlines():
        line = " ".join(line.split())
        if not line.startswith("[/"):
            rows.add(line)
    base = {
        "selfsubjectreviews.authentication.k8s.io [] [] [create]",
        "selfsubjectaccessreviews.authorization.k8s.io [] [] [create]",
        "selfsubjectrulesreviews.authorization.k8s.io [] [] [create]",
        "clustertrustbundles.certificates.k8s.io [] [] [get list watch]",
    }
    target = "deployments.apps [] [daedalus-backend-default] [get]"
    require(rows - base == ({target} if code == "k1" else set()))


def no_service(services, labels):
    for item in services:
        selector = item["spec"].get("selector")
        require(not selector or not selector.items() <= labels.items())


def validate_k1(plan, objects):
    boundary = plan.boundary
    rules = boundary["proposed_policies"] + boundary["proposed_rbac"]
    require(len(objects) == 6 and len(rules) == 5)
    for rule in rules:
        require(objects.count(rule) == 1)
    (dep,) = [o for o in objects if o["kind"] == "Deployment"]
    template = dep["spec"]["template"]
    labels = template["metadata"]["labels"]
    require(labels == {LABEL: "daedalus-connector-authority-k1"})
    require(
        labels
        == rules[0]["spec"]["podSelector"]["matchLabels"]
        == rules[1]["spec"]["endpointSelector"]["matchLabels"]
    )
    require(template["metadata"]["annotations"][ANNOTATION] == plan.version)
    spec = template["spec"]
    require(
        spec["automountServiceAccountToken"] is False
        and spec["serviceAccountName"] == plan.name
    )
    require(
        dep["spec"]["replicas"] == 1 and dep["spec"]["strategy"] == {"type": "Recreate"}
    )
    (c,) = spec["containers"]
    require(c["image"] == plan.image and c["name"] == "authority")
    require(
        not set(spec).intersection(
            ["hostNetwork", "hostPID", "hostIPC", "initContainers"]
        )
    )
    require(not c.get("ports") and c["securityContext"]["readOnlyRootFilesystem"])
    require(
        c["securityContext"]["allowPrivilegeEscalation"] is False
        and c["securityContext"]["capabilities"]["drop"] == ["ALL"]
    )
    require(
        all(
            v.keys() <= {"name", "secret", "persistentVolumeClaim", "emptyDir"}
            for v in spec["volumes"]
        )
    )
    require(
        all(
            m.get("readOnly")
            for m in c["volumeMounts"]
            if m["name"] not in ("runtime", "state")
        )
    )
    require(
        {v["secret"]["secretName"] for v in spec["volumes"] if "secret" in v}
        == {
            plan.name + "-" + s
            for s in (
                "release-" + plan.version[:16],
                "trust-" + plan.version[:16],
                "clients",
                "store",
            )
        }
    )
    require(
        [
            v["persistentVolumeClaim"]
            for v in spec["volumes"]
            if "persistentVolumeClaim" in v
        ]
        == [{"claimName": plan.name + "-state"}]
    )


def check_spec(actual, expected):
    # Account for API defaults and node placement, while rejecting added
    # containers, mounts, privileges, environment variables or commands.
    expected = deepcopy(expected)
    for key in (
        "terminationGracePeriodSeconds",
        "schedulerName",
        "restartPolicy",
        "dnsPolicy",
        "serviceAccount",
        "tolerations",
        "preemptionPolicy",
        "nodeName",
        "priority",
    ):
        if key in actual and key not in expected:
            expected[key] = actual[key]
    (container,) = expected["containers"]
    container["terminationMessagePolicy"] = "File"
    container["terminationMessagePath"] = "/dev/termination-log"
    container["readinessProbe"]["successThreshold"] = 1
    for var in container["env"]:
        if var["name"] == "POD_UID":
            var["valueFrom"]["fieldRef"]["apiVersion"] = "v1"
    require(actual == expected)


class Cluster:
    def __init__(self, context):
        self.context = context
        require(
            context
            and status.kubectl("config", "current-context").decode().strip() == context
        )

    def kube(self, *args, namespace=NAMESPACE, data=b""):
        return status.kubectl(
            f"--context={self.context}", f"--namespace={namespace}", *args, data=data
        )

    def helm(self, *args, data=b""):
        return run(
            "helm",
            "--kube-context",
            self.context,
            "--namespace",
            NAMESPACE,
            *args,
            data=data,
            timeout=440,
        )

    def get(self, kind, name, namespace=NAMESPACE):
        raw = self.kube(
            "get", kind, name, "--ignore-not-found", "-o", "json", namespace=namespace
        )
        return decode(raw) if raw else None

    def live(self, name):
        rows = decode(self.helm("list", "--all", "--filter", f"^{name}$", "-o", "json"))
        if not rows:
            return 0, {}
        (item,) = rows
        require(item["name"] == name and item["status"] == "deployed")
        return int(item["revision"]), decode(
            self.helm("get", "values", name, "-o", "json")
        )

    def apps(self, plan):
        builds = plan.builds
        roles = {
            "backend": "runtime",
            "autonomous-agent": "scheduler",
            "frontend": "frontend",
            "frontend-stream-worker": "frontend",
            "wait-for-backend": "runtime",
        }
        selector = "app.kubernetes.io/instance=daedalus"
        pods = decode(self.kube("get", "pods", "-l", selector, "-o", "json"))["items"]
        seen = set()
        for pod in pods:
            state = pod["status"]
            for container in state.get("containerStatuses", []) + state.get(
                "initContainerStatuses", []
            ):
                name = container["name"]
                if name in roles:
                    require(
                        container["ready"]
                        and container["imageID"].endswith(
                            "@sha256:" + builds[roles[name]]
                        )
                    )
                    seen.add(name)
            for c in pod["spec"]["containers"]:
                if c["name"] in ("autonomous-agent", "frontend"):
                    require(
                        [
                            e.get("value")
                            for e in c["env"]
                            if e["name"] == "AUTONOMOUS_USER_ID"
                        ]
                        == [plan.owner]
                    )
        require(seen == roles.keys())
        workers = self.get(
            "deployment", "exploration-workers", namespace="daedalus-exploration"
        )
        (agent,) = [
            e["value"]
            for c in workers["spec"]["template"]["spec"]["containers"]
            for e in c.get("env", [])
            if e["name"] == "AGENT_IMAGE"
        ]
        require(agent.endswith("@sha256:" + builds["worker"]))

    def k1(self, plan):
        binding = plan.binding
        svc = self.get("service", "kubernetes", "default")["spec"]
        require(
            svc["type"] == "ClusterIP" and any(p["port"] == 443 for p in svc["ports"])
        )
        require(
            binding["peer"]
            == plan.boundary["peer"]
            == dict(host="kubernetes.default.svc", address=svc["clusterIP"], port=443)
        )
        target = self.get("deployment.apps", status.TARGET)["metadata"]
        require(not target.get("deletionTimestamp"))
        require(
            binding["scope"]
            == dict(
                owner=plan.owner,
                cluster="site-kubernetes",
                namespace=NAMESPACE,
                deployment=status.TARGET,
                uid=target["uid"],
            )
        )
        require(binding["account"] == f"system:serviceaccount:{NAMESPACE}:{plan.name}")
        ca = self.get("configmap", "kube-root-ca.crt")["data"]["ca.crt"].encode()
        plan.mounts(ca)
        rendered = run(
            "helm",
            "template",
            plan.name,
            str(K1),
            "--namespace",
            NAMESPACE,
            "-f",
            "-",
            data=encode(plan.values),
        )
        plan.rendered = list(yaml.safe_load_all(rendered))
        validate_k1(plan, plan.rendered)

    def permissions(self, plan):
        group = "system:serviceaccounts"
        rules = self.kube(
            "auth",
            "can-i",
            "--list",
            "--no-headers",
            f"--as=system:serviceaccount:{NAMESPACE}:{plan.name}",
            "--as-group=system:authenticated",
            f"--as-group={group}",
            f"--as-group={group}:{NAMESPACE}",
        )
        effective_permissions(rules, plan.code)

    def boundary(self, plan):
        self.permissions(plan)
        for obj in plan.rendered:
            kind = obj["kind"]
            if kind == "Deployment":
                continue
            live = self.get(kind, obj["metadata"]["name"])
            # The API omits empty ingress and egress arrays on a deny rule.
            if kind == "NetworkPolicy":
                for direction in ("ingress", "egress"):
                    if direction in obj["spec"]:
                        live["spec"].setdefault(direction, [])
            if kind == "Service":
                for key in ("clusterIP", "selector", "ports"):
                    require(live["spec"][key] == obj["spec"][key])
                require(
                    live["spec"]["type"] == "ClusterIP"
                    and not live["spec"].get("externalIPs")
                )
            else:
                for key in set(obj) - {"metadata"}:
                    require(obj[key] == live[key])
        labels = {LABEL: "daedalus-connector-authority-" + plan.code}
        no_service(decode(self.kube("get", "services", "-o", "json"))["items"], labels)

    def workloads(self, plan):
        for obj in plan.rendered:
            if obj["kind"] != "Deployment":
                continue
            name = obj["metadata"]["name"]
            expected = obj["spec"]["template"]
            live = self.get("deployment", name)["spec"]
            require(live["replicas"] == 1 and live["strategy"] == {"type": "Recreate"})
            require(live["selector"] == obj["spec"]["selector"])
            require(
                live["template"]["metadata"]["labels"] == expected["metadata"]["labels"]
            )
            check_spec(live["template"]["spec"], expected["spec"])
            (pod,) = decode(
                self.kube("get", "pods", "-l", f"{LABEL}={name}", "-o", "json")
            )["items"]
            require(not pod["metadata"].get("deletionTimestamp"))
            require(pod["metadata"]["annotations"][ANNOTATION] == plan.version)
            check_spec(pod["spec"], expected["spec"])
            (container,) = pod["status"]["containerStatuses"]
            require(
                container["ready"]
                and container["imageID"].endswith(
                    "@sha256:" + plan.builds["authority_image"]
                )
            )
            if container["name"] == "receiver":
                slices = decode(
                    self.kube(
                        "get",
                        "endpointslices.discovery.k8s.io",
                        "-l",
                        "kubernetes.io/service-name=" + name,
                        "-o",
                        "json",
                    )
                )["items"]
                (endpoint,) = [e for s in slices for e in s["endpoints"]]
                require(endpoint["targetRef"]["uid"] == pod["metadata"]["uid"])
                require(
                    endpoint["addresses"] == [pod["status"]["podIP"]]
                    and endpoint["conditions"]["ready"]
                )

    def write_object(self, kind, name, files, *, apply, immutable=True):
        """Reject name collisions. Never replace an existing key or signed release."""
        key = "data" if kind == "Secret" else "binaryData"
        data = {k: base64.b64encode(v).decode() for k, v in files.items()}
        obj = {
            "apiVersion": "v1",
            "kind": kind,
            "metadata": {"name": name, "namespace": NAMESPACE},
            key: data,
            "immutable": immutable,
        }
        found = self.get(kind, name)
        if not found and not apply:
            return False
        if not found:
            self.kube("create", "-f", "-", "-o", "name", data=encode(obj))
            found = self.get(kind, name)
        require(found.get("immutable", False) == immutable and found[key] == data)
        require(kind == "Secret" or not found.get("data"))
        return True

    def authority(self, plan, version):
        label = LABEL + "=daedalus-connector-authority-" + plan.code
        pods = decode(self.kube("get", "pods", "-l", label, "-o", "json"))["items"]
        (pod,) = pods
        require(not pod["metadata"].get("deletionTimestamp"))
        require(pod["metadata"]["annotations"][ANNOTATION] == version)
        require(
            pod["spec"]["serviceAccountName"] == plan.name
            and pod["spec"]["automountServiceAccountToken"] is False
        )
        require(
            not pod["spec"].get("initContainers")
            and not pod["spec"].get("ephemeralContainers")
        )
        (container,) = pod["status"]["containerStatuses"]
        require(container["name"] == "authority" and container["ready"])
        require(
            container["imageID"].endswith("@sha256:" + plan.builds["authority_image"])
        )
        return pod["metadata"]["name"]

    def wait_registry(self, plan, kind, digest):
        if kind == "clients":
            label = "daedalus-connector-authority-" + plan.code
            path = "/clients/clients.json"
        else:
            require(kind == "registry" and plan.code == "g1")
            label = plan.name + "-receiver"
            path = "/access/registry.json"
        (pod,) = decode(
            self.kube("get", "pods", "-l", f"{LABEL}={label}", "-o", "json")
        )["items"]
        wait = """
from hashlib import sha256
from pathlib import Path
import sys,time
for attempt in range(100):
    if sha256(Path(sys.argv[1]).read_bytes()).hexdigest()==sys.argv[2]:
        sys.exit(0)
    time.sleep(1)
sys.exit(1)
"""
        run(
            "kubectl",
            f"--context={self.context}",
            f"--namespace={NAMESPACE}",
            "--request-timeout=110s",
            "exec",
            pod["metadata"]["name"],
            "--",
            "python",
            "-c",
            wait,
            path,
            digest,
            timeout=120,
        )

    def journal(self, pod, *, backup=False):
        # The permission service is the sole writer. Take a consistent online
        # backup through SQLite even when the journal has a separate WAL.
        check = """
import sqlite3,sys
db=sqlite3.connect('file:/state/private/authority.db?mode=ro',uri=True)
if (db.execute('PRAGMA quick_check').fetchone()!=('ok',)
    or db.execute("SELECT 1 FROM actions WHERE state IN ('pending','ready','sending','uncertain')").fetchone()
    or db.execute("SELECT 1 FROM connections").fetchone()
    or db.execute("SELECT 1 FROM grants").fetchone()):
    sys.exit(1)
"""
        if backup:
            check += """
out=sqlite3.connect(':memory:')
db.backup(out)
sys.stdout.buffer.write(out.serialize())
"""
        data = self.kube("exec", pod, "-c", "authority", "--", "python", "-c", check)
        if backup:
            require(data.startswith(b"SQLite format 3\x00"))
        return data
