"""Rotate expiring caller and receiver registrations without changing permissions."""

import base64
import secrets
import time

import connector_receiver as receiver
import connector_status as status
from connector_cluster import replace
from connectors.contract import decode, encode, require
from connectors.release import sha

DAY = 86400


def callers(owner):
    tokens = {role: secrets.token_urlsafe(48) for role in ("host", "enrollment")}
    expires = int(time.time()) + 30 * DAY
    registry = {
        sha(t.encode()): dict(owner=owner, role=role, expires=expires)
        for role, t in tokens.items()
    }
    return tokens, registry


def rotate(cluster, plan, state, *, active, current):
    """Resume a partial replacement with the same credentials and resource version."""
    pending = state / "rotation.json"
    if pending.exists():
        change = decode(status.private(pending))
        require(change["release"] == plan.version)
        publish(cluster, plan, state, change, active)
        pending.unlink()

    def stage(kind, prior, new, values):
        change = dict(
            release=plan.version, kind=kind, prior=sha(prior), new=new, values=values
        )
        replace(pending, encode(change))
        publish(cluster, plan, state, change, active)
        pending.unlink()

    clients = status.private(state / "clients.json")
    registrations = decode(clients)
    require(len(registrations) == 2)
    for role in ("host", "enrollment"):
        token = status.private(state / "callers" / (role + ".token")).strip()
        entry = registrations[sha(token)]
        require(entry == dict(role=role, owner=plan.owner, expires=entry["expires"]))
    if min(entry["expires"] for entry in registrations.values()) < time.time() + DAY:
        tokens, entries = callers(plan.owner)
        stage("clients", clients, entries, tokens)
    if current and plan.code == "g1":
        path = state / (plan.version + ".json")
        info = decode(status.private(path))
        require(len(info["registry"]) == 1)
        entry = info["registry"][sha(info["token"].encode())]
        require(
            entry
            == dict(
                {k: plan.binding[k] for k in receiver.FIELDS}, expires=entry["expires"]
            )
        )
        expires = min(plan.index["expires"], int(time.time()) + 30 * DAY)
        if entry["expires"] < time.time() + DAY and expires > entry["expires"]:
            token, registry = receiver.grant(plan.release, plan.binding, expires)
            stage("registry", encode(info["registry"]), registry, {"token": token})


def publish(cluster, plan, state, change, active):
    plan.release.current()
    name = plan.name + "-clients"
    kind = change["kind"]
    values = change["values"]
    registry = change["new"]
    if kind == "clients":
        require(values.keys() == {"host", "enrollment"} and len(registry) == 2)
        for role, token in values.items():
            entry = registry[sha(token.encode())]
            require(
                entry == dict(owner=plan.owner, role=role, expires=entry["expires"])
            )
    else:
        require(kind == "registry" and plan.code == "g1" and active)
        name = plan.name + "-registry-" + plan.version[:16]
        require(len(registry) == 1)
        entry = registry[sha(values["token"].encode())]
        require(
            entry
            == dict(
                {k: plan.binding[k] for k in receiver.FIELDS}, expires=entry["expires"]
            )
        )
        require(entry["expires"] <= plan.index["expires"])
    raw = encode(registry)
    key = kind + ".json"
    obj = cluster.get("secret", name)
    require(obj and not obj.get("immutable") and obj["data"].keys() == {key})
    old = base64.b64decode(obj["data"][key], validate=True)
    if old != raw:
        require(sha(old) == change["prior"])
        obj["data"][key] = base64.b64encode(raw).decode()
        cluster.kube("replace", "-f", "-", "-o", "name", data=encode(obj))
    if active:
        cluster.wait_registry(plan, kind, sha(raw))
    if kind == "clients":
        for role, token in values.items():
            replace(state / "callers" / (role + ".token"), token.encode())
        replace(state / "clients.json", raw)
    else:
        replace(
            state / (plan.version + ".json"),
            encode(dict(token=values["token"], registry=registry)),
        )
    print(f"{plan.code.upper()} rotated {kind} credentials.")
