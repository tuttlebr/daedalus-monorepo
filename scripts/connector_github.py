"""Issue an installation credential for a signed private GitHub G1 binding.

For a direct api.github.com peer, sign account github:APP:INSTALLATION:REPO
using numeric IDs, and pin the repository node ID and full commit SHA in
scope. The operator profile contains integer app_id, installation_id,
repository_id and GitHub owner and repository names. Pass one owner-only
PEM or GitHub App JWT file. The returned connect parameters are confidential.
This code is separate from the anonymous public repository receiver.
"""

import base64
import contextlib
import os
import re
import stat
import sys
import time
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "submodules/daedalus-agent")
)

from connectors.contract import decode, encode, identifier, require
from connectors.release import binding_id, sha
from connectors.transport import (
    PinnedConnection,
    _receipt,
    validate_path,
    validate_peer,
)

IDENTITY = """query Identity($repo:ID!, $base:GitObjectID!) {
  node(id:$repo) { ... on Repository {
    id object(oid:$base) { ... on Commit { oid } }
  } }
}"""


def _private(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid())
        require(not info.st_mode & 0o077 and info.st_nlink == 1)
        data = stream.read(32769)
        require(0 < len(data) <= 32768)
        return data


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


def _claims(part):
    raw = base64.urlsafe_b64decode(part + b"=" * (-len(part) % 4))
    require(_b64(raw) == part)
    return decode(raw)


def _jwt(app_id, private_key, app_jwt):
    require((private_key is None) != (app_jwt is None))
    now = int(time.time())
    if private_key is not None:
        key = serialization.load_pem_private_key(_private(private_key), password=None)
        require(isinstance(key, rsa.RSAPrivateKey) and key.key_size >= 2048)
        header = _b64(encode({"alg": "RS256", "typ": "JWT"}))
        claims = _b64(encode({"iss": str(app_id), "iat": now - 60, "exp": now + 480}))
        message = header + b"." + claims
        signature = key.sign(message, padding.PKCS1v15(), hashes.SHA256())
        return (message + b"." + _b64(signature)).decode("ascii")

    # The provider authenticates the supplied signature and installation.
    # Local checks keep PATs and arbitrary strings out of this flow.
    jwt = _private(app_jwt).strip()
    require(
        len(jwt) <= 8192
        and re.fullmatch(rb"[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+", jwt)
    )
    header, payload, _ = jwt.split(b".")
    require(_claims(header)["alg"] == "RS256")
    claims = _claims(payload)
    require(type(claims["iss"]) in (str, int) and str(claims["iss"]))
    require(type(claims["iat"]) is int and type(claims["exp"]) is int)
    require(now - 660 <= claims["iat"] <= now < claims["exp"] <= now + 600)
    return jwt.decode("ascii")


def _api(peer, bearer, method, path, body=None):
    validate_path(path)
    conn = PinnedConnection(peer)
    try:
        conn.request(
            method,
            path,
            encode(body) if body is not None else None,
            {
                "Authorization": "Bearer " + bearer,
                "User-Agent": "Daedalus-Connector",
                "Accept": "application/json"
                if path == "/graphql"
                else "application/vnd.github+json",
                "X-GitHub-Api-Version": "2026-03-10",
                "Content-Type": "application/json",
                "Connection": "close",
            },
        )
        response = conn.getresponse()
        if method == "DELETE":
            require(response.status == 204)
            return None
        require(response.status == (201 if path.endswith("/access_tokens") else 200))
        return _receipt(response, bearer)
    finally:
        conn.close()


def _repo(repo, profile, node):
    require(type(repo["id"]) is int and repo["id"] == profile["repository_id"])
    require(repo["node_id"] == node)
    require(repo["full_name"] == profile["owner"] + "/" + profile["repository"])


def issue(release, binding, profile, *, private_key=None, app_jwt=None):
    """Return enrollment parameters only after verifying the signed provider scope."""
    release.current()
    require(encode(binding) == encode(release.bindings[binding_id(binding)]))
    require(binding["operation"] == "github.read_commit")
    peer = binding["peer"]
    validate_peer(peer)
    require(peer["host"] == "api.github.com" and peer["port"] == 443)
    require(
        profile.keys()
        == {"app_id", "installation_id", "repository_id", "owner", "repository"}
    )
    app, installation, repo = (
        profile["app_id"],
        profile["installation_id"],
        profile["repository_id"],
    )
    require(all(type(n) is int and n > 0 for n in (app, installation, repo)))
    require(binding["account"] == f"github:{app}:{installation}:{repo}")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", profile["owner"]))
    require(re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", profile["repository"]))
    require(profile["repository"] not in (".", ".."))
    scope = binding["scope"]
    require(
        scope.keys() == {"owner", "repository_id", "base"}
        and scope["owner"] == binding["owner"]
    )
    node, base = identifier(scope["repository_id"]), scope["base"]
    require(re.fullmatch("[0-9a-f]{40}", base))
    review = (release.directory / "review.json").read_bytes()
    require(sha(review) == release.version)
    deadline = decode(review)["expires"]
    jwt = _jwt(app, private_key, app_jwt)
    route = f"/app/installations/{installation}"

    def send(bearer, method, path, body=None):
        release.current()
        return _api(peer, bearer, method, path, body)

    identity = send(jwt, "GET", route)
    require(type(identity["app_id"]) is int and identity["app_id"] == app)
    require(type(identity["id"]) is int and identity["id"] == installation)
    require(
        identity["account"]["login"] == profile["owner"]
        and identity["suspended_at"] is None
    )
    require(identity["target_type"] in ("User", "Organization"))
    read = {"contents": "read"}
    issued = send(
        jwt,
        "POST",
        route + "/access_tokens",
        {"repository_ids": [repo], "permissions": read},
    )
    token = issued["token"]
    require(isinstance(token, str) and re.fullmatch("[!-~]{12,8192}", token))
    try:
        require(issued["permissions"] in (read, {**read, "metadata": "read"}))
        require(issued.get("repository_selection", "selected") == "selected")
        if "repositories" in issued:
            (target,) = issued["repositories"]
            _repo(target, profile, node)
        expires = datetime.fromisoformat(issued["expires_at"])
        require(expires.tzinfo is not None)
        require(time.time() + 60 < expires.timestamp() <= time.time() + 3660)
        # Check the token's effective access independently of the mint response.
        access = send(token, "GET", "/installation/repositories?per_page=2")
        require(type(access["total_count"]) is int and access["total_count"] == 1)
        (target,) = access["repositories"]
        _repo(target, profile, node)
        check = send(
            token,
            "POST",
            "/graphql",
            {"query": IDENTITY, "variables": {"repo": node, "base": base}},
        )
        require("errors" not in check)
        result = check["data"]["node"]
        require(result["id"] == node and result["object"]["oid"] == base)
        release.current()
        cutoff = min(deadline, int(expires.timestamp()) - 60)
        require(cutoff > time.time())
        return {
            "operation": binding["operation"],
            "resource": binding["resource"],
            "credential": token,
            "expires": cutoff,
        }
    except Exception:
        # Revoke only this newly minted credential, never retry issuance.
        with contextlib.suppress(Exception):
            send(token, "DELETE", "/installation/token")
        raise
