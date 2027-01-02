"""Render the isolated G1 chart offline for review and staged installation."""

import ipaddress
import json
import os
import re
import subprocess
from pathlib import Path

import yaml

CHART = Path(__file__).resolve().parents[1] / "deploy/connector-g1"
RELEASE = "daedalus-connector-g1"
NAMESPACE = "daedalus"
PRIVATE = tuple(
    ipaddress.ip_network(cidr)
    for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


def values(
    image: str,
    version: str,
    address: str,
    github_ip: str,
    repository: str,
    *,
    enabled: bool,
) -> dict:
    """Require the exact same reviewed settings even before Pods are enabled."""
    if type(enabled) is not bool or not all(
        type(v) is str for v in (image, version, address, github_ip, repository)
    ):
        raise ValueError("Invalid G1 value type")
    if not re.fullmatch(r"[A-Za-z0-9._:/-]+@sha256:[a-f0-9]{64}", image):
        raise ValueError("Pin the G1 image by SHA-256 digest")
    if not re.fullmatch("[a-f0-9]{64}", version):
        raise ValueError("Expected a G1 review digest")
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}", repository
    ) or repository.split("/")[1] in (".", ".."):
        raise ValueError("Expected the GitHub owner and repository")
    service, upstream = map(ipaddress.IPv4Address, (address, github_ip))
    if not any(service in network for network in PRIVATE):
        raise ValueError("A private IPv4 ClusterIP is required")
    if not upstream.is_global or upstream.is_multicast or upstream.is_reserved:
        raise ValueError("A public IPv4 address for api.github.com is required")
    return {
        "enabled": enabled,
        "image": image,
        "reviewSha256": version,
        "address": address,
        "githubIP": github_ip,
        "repository": repository,
    }


def render(
    image: str,
    version: str,
    address: str,
    github_ip: str,
    repository: str,
    *,
    enabled: bool,
) -> list[dict]:
    config = values(image, version, address, github_ip, repository, enabled=enabled)
    command = [
        "helm",
        "template",
        RELEASE,
        str(CHART),
        "--namespace",
        NAMESPACE,
        "-f",
        "-",
    ]
    raw = subprocess.check_output(
        command,
        input=json.dumps(config).encode(),
        timeout=30,
        env={**os.environ, "KUBECONFIG": os.devnull},
    )
    return [doc for doc in yaml.safe_load_all(raw) if doc is not None]
