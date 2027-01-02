"""Scoped curated search and existing-bank recall for the isolated authority."""

import argparse
import http.client
import ipaddress
import math
import os
import re
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).absolute().parent))

from connector_receiver import configure, start
from connectors import knowledge
from connectors.contract import Request, encode, require
from connectors.transport import _receipt, validate_peer

CONTEXT = "context.search_curated"
MEMORY = "hindsight.recall"
NETWORKS = tuple(
    map(
        ipaddress.ip_network,
        ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"),
    )
)


def validate_account(binding):
    if binding["operation"] == CONTEXT:
        account = binding["account"]
        require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,31}", account))
        require(account.lower() != "root")
    else:
        require(binding["operation"] == MEMORY)
        require(binding["account"] == knowledge._bank(binding["owner"]))


class Provider:
    """Access only the reviewed numeric ClusterIPs on provider-owned ports."""

    def __init__(self, args):
        self.credential = args.provider
        if args.operation == CONTEXT:
            self.servers = {
                "embed": (args.embedder_ip, 8000),
                "search": (args.milvus_ip, 19530),
                "rerank": (args.reranker_ip, 8000),
            }
        else:
            self.servers = {"memory": (args.hindsight_ip, 8888)}
        for name, (ip, port) in self.servers.items():
            validate_peer({"host": name, "address": ip, "port": port})
            require(any(ipaddress.ip_address(ip) in net for net in NETWORKS))

    def __call__(self, binding, service, path, body, recheck):
        with self.credential.open("rb") as file:
            info = os.fstat(file.fileno())
            require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o027)
            require(info.st_size <= 8194)
            credential = file.read(8195).decode("ascii").strip()
        require(re.fullmatch(r"[!-~]{12,8192}", credential))
        if binding["operation"] == CONTEXT:
            require(credential.startswith(binding["account"] + ":"))
            require(credential.split(":", 1)[1])
        headers = {"Content-Type": "application/json", "Connection": "close"}
        if service in ("search", "memory"):
            headers["Authorization"] = "Bearer " + credential
        # The existing internal services speak HTTP. Do not follow redirects,
        # consult ambient proxies or forward the caller's capability.
        client = http.client.HTTPConnection(*self.servers[service], timeout=5)
        try:
            client.connect()
            require(client.sock.getpeername()[:2] == self.servers[service])
            recheck()
            if body is None:
                client.request("GET", path, headers=headers)
            else:
                client.request("POST", path, encode(body), headers)
            return _receipt(client.getresponse(), credential)
        finally:
            client.close()


def search(query, collection, send):
    result = send(
        "embed",
        "/v1/embeddings",
        {
            "model": "nvidia/Nemotron-3.5-Embed-1B-NVFP4",
            "messages": [
                {"role": "query", "content": [{"type": "text", "text": query}]}
            ],
            "truncate_prompt_tokens": 10240,
        },
    )
    (record,) = result["data"]
    vector = record["embedding"]
    require(type(vector) is list and len(vector) == 2048)
    require(all(type(x) in (int, float) and math.isfinite(x) for x in vector))
    result = send(
        "search",
        "/v2/vectordb/entities/search",
        {
            "dbName": "default",
            "collectionName": collection,
            "annsField": "vector",
            "data": [vector],
            "outputFields": ["text"],
            "limit": 10,
            "searchParams": {"metricType": "COSINE", "params": {"ef": 64}},
        },
    )
    require(type(result["code"]) is int and result["code"] == 0)
    hits = result["data"]
    require(type(hits) is list and len(hits) <= 10)
    if not hits:
        return {"results": []}
    texts = [knowledge._text(item["text"], 4096) for item in hits]
    size = min(5, len(texts))
    ranking = send(
        "rerank",
        "/rerank",
        {
            "model": "Nemotron-3.5-Rerank-8B",
            "query": query,
            "documents": texts,
            "top_n": size,
        },
    )
    indices = [item["index"] for item in ranking["results"]]
    require(len(indices) == len(set(indices)) == size)
    require(all(type(i) is int and 0 <= i < len(texts) for i in indices))
    return {"results": [{"text": texts[i]} for i in indices]}


class Knowledge:
    def __init__(self, upstream):
        self.upstream = upstream

    def __call__(self, binding, method, path, body, recheck):
        require(method == "POST" and type(body) is dict)
        validate_account(binding)
        # Only the query comes from the request. Reconstruct the whole wire
        # contract from the signed scope before looking up provider credentials.
        request = Request(
            binding["owner"],
            "read",
            "read",
            "",
            "",
            "interactive",
            binding["operation"],
            binding["resource"],
            {"query": body["query"]},
        )

        def send(service, route, params=None):
            recheck()
            return self.upstream(binding, service, route, params, recheck)

        def adapter(verb, route, expected):
            require(
                verb == method and path == route and encode(body) == encode(expected)
            )
            if request.operation == CONTEXT:
                return search(expected["query"], expected["collection"], send)
            # Unlike bank initialization, this read never requests a create.
            bank = knowledge._bank(request.owner)
            banks = send("memory", "/v1/default/banks")["banks"]
            require(
                type(banks) is list and sum(b["bank_id"] == bank for b in banks) == 1
            )
            return send("memory", route, expected)

        return knowledge.execute(request, binding["scope"], adapter)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    configure(parser)
    parser.add_argument("--operation", choices=(CONTEXT, MEMORY), required=True)
    parser.add_argument("--provider", type=Path, default=Path("/provider/credential"))
    for name in ("embedder", "reranker", "milvus", "hindsight"):
        parser.add_argument(f"--{name}-ip")
    args = parser.parse_args()
    start(args, (args.operation,), Knowledge(Provider(args)))


if __name__ == "__main__":
    main()
