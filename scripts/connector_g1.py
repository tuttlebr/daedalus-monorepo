"""Prepare and verify a G1 public repository binding against its real provider."""

import ipaddress
import secrets
import socket
import tempfile
import time
from pathlib import Path

import connector_g1_resources as chart
import connector_g1_tls as tls
import connector_public_github as github
import connector_receiver as receiver
import connector_status as status
from connector_cluster import NAMESPACE, ROOT, replace, run
from connectors.contract import decode, encode, require
from connectors.release import sha

SERVICE = chart.RELEASE + "-receiver"
HOST = f"{SERVICE}.{NAMESPACE}.svc"
REPOSITORY = "tuttlebr/daedalus-monorepo"


def sources():
    return {
        name: (ROOT / "scripts" / name).read_bytes()
        for name in ("connector_public_github.py", "connector_receiver.py")
    }


def boundary(image, address, ip, ca):
    # The review digest is derived from this boundary. Normalize just that
    # template parameter before hashing the rendered chart.
    manifest = chart.render(image, "0" * 64, address, ip, REPOSITORY, enabled=True)
    return dict(
        ca_sha256=ca,
        repository=REPOSITORY,
        github_ip=ip,
        address=address,
        manifests_sha256=sha(encode(manifest)),
        receiver_sha256={name: sha(data) for name, data in sources().items()},
    )


def service_address(cluster, image, ip):
    existing = cluster.get("service", SERVICE)
    if existing:
        require(
            existing["metadata"]["annotations"]["meta.helm.sh/release-name"]
            == chart.RELEASE
        )
        return existing["spec"]["clusterIP"]
    # A server dry run can return a synthetic address outside this cluster's
    # Service range. Choose from the actual CIDR and validate the explicit IP.
    config = cluster.get("servicecidrs.networking.k8s.io", "kubernetes")
    network = ipaddress.IPv4Network(config["spec"]["cidrs"][0])
    require(network.num_addresses >= 8)
    low = min(256, max(2, network.num_addresses // 8))
    for _ in range(16):
        address = str(network[low + secrets.randbelow(network.num_addresses - low - 1)])
        if cluster.get("ipaddresses.networking.k8s.io", address) is None:
            manifests = chart.render(
                image, "0" * 64, address, ip, REPOSITORY, enabled=False
            )
            (service,) = [o for o in manifests if o["kind"] == "Service"]
            checked = decode(
                cluster.kube(
                    "create",
                    "-f",
                    "-",
                    "--dry-run=server",
                    "-o",
                    "json",
                    data=encode(service),
                )
            )
            require(checked["spec"]["clusterIP"] == address)
            return address
    raise ValueError("No free Service IP selected.")


def prepare(cluster, k1, state, root):
    import connector_prepare

    base = (
        run("git", "rev-parse", "--verify", "refs/remotes/origin/main^{commit}")
        .decode()
        .strip()
    )
    upstream = (
        run("git", "ls-remote", "--exit-code", "origin", "refs/heads/main")
        .decode()
        .split()
    )
    require(upstream == [base, "refs/heads/main"])
    ip = socket.gethostbyname("api.github.com")
    number, node, _, _ = github.discover(ip, REPOSITORY, base)
    address = service_address(cluster, k1.image, ip)
    ca = tls.create(state / "tls", HOST)
    spec = boundary(k1.image, address, ip, ca)
    binding = dict(
        owner=k1.owner,
        operation=github.OPERATION,
        resource=github.RESOURCE,
        account=f"github-public:{number}",
        credential_version="g1-" + secrets.token_hex(12),
        scope=dict(owner=k1.owner, repository_id=node, base=base),
        peer=dict(host=HOST, address=address, port=8443),
    )
    with tempfile.TemporaryDirectory(dir=state) as tmp:
        path = Path(tmp)
        (path / "bindings.json").write_bytes(encode([binding]))
        (path / "builds.json").write_bytes(
            encode(dict(k1.builds, egress=sha(encode(spec))))
        )
        (path / "boundary.json").write_bytes(encode(spec))
        (path / "authority.ref").write_text(k1.image + "\n")
        work = connector_prepare.prepare(path, root)
    replace(state / "pending", str(work).encode())
    print(f"Prepared GitHub read for {REPOSITORY} at {base[:12]}.\n{work}")
    print("Run make deploy in a terminal to review, sign and install.")
    return work


def preflight(plan, state):
    b = plan.binding
    scope = b["scope"]
    spec = plan.boundary
    address, ip, ca = spec["address"], spec["github_ip"], spec["ca_sha256"]
    require(spec == boundary(plan.image, address, ip, ca))
    require(b["operation"] == github.OPERATION and b["resource"] == github.RESOURCE)
    require(b["peer"] == dict(host=HOST, address=address, port=8443))
    require(
        set(scope) == {"owner", "base", "repository_id"}
        and scope["owner"] == b["owner"]
    )
    trust, cert, key = tls.load(state / "tls", HOST, ca)
    plan.mounts(trust)
    plan.immutable("Secret", "tls", {"tls.crt": cert, "tls.key": key})
    code = sources()
    require({k: sha(v) for k, v in code.items()} == spec["receiver_sha256"])
    plan.immutable("ConfigMap", "code", code)
    values = (plan.image, plan.version, address, ip, REPOSITORY)
    plan.values = chart.values(*values, enabled=True)
    plan.rendered = chart.render(*values, enabled=True)
    number, node, added, removed = github.discover(ip, REPOSITORY, scope["base"])
    require(
        b["account"] == f"github-public:{number}" and scope["repository_id"] == node
    )
    plan.expected = dict(oid=scope["base"], additions=added, deletions=removed)


def credentials(plan, state, *, create):
    path = state / (plan.version + ".json")
    if not path.exists():
        if not create:
            return False
        expires = min(plan.index["expires"], int(time.time()) + 30 * 86400)
        token, registry = receiver.grant(plan.release, plan.binding, expires)
        replace(path, encode(dict(token=token, registry=registry)))
    data = decode(status.private(path))
    require(len(data["registry"]) == 1)
    require(
        data["token"].startswith(
            receiver.fingerprint([plan.version, plan.binding]) + "."
        )
    )
    entry = data["registry"][sha(data["token"].encode())]
    require(
        entry
        == dict({k: plan.binding[k] for k in receiver.FIELDS}, expires=entry["expires"])
    )
    require(time.time() + 120 < entry["expires"] <= plan.index["expires"])
    plan.immutable("Secret", "registry", {"registry.json": encode(data["registry"])})
    plan.credential = data["token"], entry["expires"]
    return True


def read(plan, cluster, state, fd):
    def compare(result):
        require(result == plan.expected)
        return result

    def credential(_name, _uid):
        token, expires = plan.credential
        return token, min(int(time.time()) + 540, expires)

    return status.read_once(
        state,
        fd,
        plan.release,
        cluster.kube,
        "g1",
        {"base": plan.binding["scope"]["base"]},
        credential,
        compare,
    )
