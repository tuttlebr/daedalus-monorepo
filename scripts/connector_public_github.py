"""Serve the exact G1 commit query for one public repository over HTTPS.

The caller credential ends at the receiver. Both GitHub requests are anonymous
and use the reviewed numeric API address. A moved or private repository,
unknown commit or rate limit stops the read.
"""

import argparse
import ipaddress
import re
import sys
from pathlib import Path

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
if HERE in (Path("/srv/scripts"), Path("/opt/scripts")):
    sys.path.insert(1, "/srv")

from connector_receiver import configure, start
from connectors import infrastructure
from connectors.contract import decode, identifier, require
from connectors.transport import LIMIT, PinnedConnection, validate_peer

OPERATION = "github.read_commit"
RESOURCE = "monorepo-commit"
HEADERS = {
    "User-Agent": "Daedalus-Connector",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2026-03-10",
    "Connection": "close",
}


def _get(peer, path, recheck):
    recheck()
    conn = PinnedConnection(peer)
    try:
        conn.request("GET", path, headers=HEADERS)
        response = conn.getresponse()
        require(response.status == 200)
        headers = response.headers
        (mime,) = headers.get_all("Content-Type", [])
        require(mime.split(";")[0].strip().lower() == "application/json")
        require("Content-Encoding" not in headers)
        lengths = headers.get_all("Content-Length", [])
        if lengths:
            require("Transfer-Encoding" not in headers)
            (length,) = lengths
            require(re.fullmatch("[0-9]{1,10}", length) and int(length) <= LIMIT)
        else:
            require(
                response.chunked and headers.get_all("Transfer-Encoding") == ["chunked"]
            )
        raw = response.read(LIMIT + 1)
        require(len(raw) <= LIMIT and (not lengths or len(raw) == int(length)))
        return decode(raw)
    finally:
        conn.close()


class PublicGitHub:
    def __init__(self, address, repository):
        self.peer = {"host": "api.github.com", "address": address, "port": 443}
        validate_peer(self.peer)
        require(ipaddress.ip_address(address).is_global)
        require(
            re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}", repository
            )
        )
        require(repository.split("/")[1] not in (".", ".."))
        self.repository = repository

    def read(self, base, recheck, expected=None):
        require(re.fullmatch("[0-9a-f]{40}", base))
        root = "/repos/" + self.repository
        repo = _get(self.peer, root, recheck)
        require(repo["private"] is False and repo["visibility"] == "public")
        require(repo["full_name"] == self.repository)
        number, node = repo["id"], identifier(repo["node_id"])
        require(type(number) is int and number > 0)
        if expected is not None:
            require((number, node) == expected)
        commit = _get(self.peer, root + "/commits/" + base, recheck)
        require(commit["sha"] == base)
        stats = commit["stats"]
        counts = stats["additions"], stats["deletions"]
        require(all(type(n) is int and 0 <= n < 2**31 for n in counts))
        return number, node, *counts

    def __call__(self, binding, method, path, body, recheck):
        require(binding["operation"] == OPERATION and binding["resource"] == RESOURCE)
        require(method == "POST" and path == "/graphql")
        scope = binding["scope"]
        require(scope.keys() == {"owner", "repository_id", "base"})
        require(scope["owner"] == binding["owner"])
        base, node = scope["base"], identifier(scope["repository_id"])
        require(
            body
            == {
                "query": infrastructure._COMMIT,
                "variables": {"repo": node, "base": base},
            }
        )
        account = re.fullmatch(r"github-public:([1-9][0-9]{0,18})", binding["account"])
        require(account)
        _, _, additions, deletions = self.read(base, recheck, (int(account[1]), node))
        obj = {"oid": base, "additions": additions, "deletions": deletions}
        return {"data": {"node": {"id": node, "object": obj}}}


def discover(address, repository, base):
    """Operator-only public metadata lookup for preparing a review."""
    return PublicGitHub(address, repository).read(base, lambda: None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    configure(parser)
    parser.add_argument("--github-ip", required=True)
    parser.add_argument("--repository", required=True)
    args = parser.parse_args()
    start(args, (OPERATION,), PublicGitHub(args.github_ip, args.repository))


if __name__ == "__main__":
    main()
