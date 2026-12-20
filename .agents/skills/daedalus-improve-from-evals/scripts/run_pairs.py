#!/usr/bin/env python3
"""Inspect question/output CSVs or collect independent answers from the Daedalus app."""

import argparse
import csv
import hashlib
import http.client
import io
import json
import os
import stat
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

MAX_BYTES = 2 * 1024 * 1024


def secret(path):
    # No secret value is ever included in exception messages or artifacts.
    with Path(path).expanduser().open() as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError(
                "API key file must be a regular file with mode 0600 or 0400"
            )
        value = stream.read(8193).strip()
    if not value or len(value) > 8192 or any(c.isspace() for c in value):
        raise ValueError("API key file must contain one nonempty token")
    return value


def endpoint(url):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("endpoint must be an HTTP(S) URL")
    if parsed.username is not None or parsed.query or parsed.fragment:
        raise ValueError("endpoint must not contain credentials, query or fragment")
    return parsed


def wire(url, body, headers, timeout):
    """No redirects, no implicit retries; total deadline includes streaming reads."""
    parsed = endpoint(url)
    cls = (
        http.client.HTTPSConnection
        if parsed.scheme == "https"
        else http.client.HTTPConnection
    )
    connection = cls(parsed.hostname, parsed.port, timeout=timeout)
    deadline = time.monotonic() + timeout
    try:
        connection.request(
            "POST",
            parsed.path or "/",
            json.dumps(body).encode(),
            {"Content-Type": "application/json", **headers},
        )
        response = connection.getresponse()
        data = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("request deadline")
            # HTTPResponse may own the socket after Connection: close.
            sock = connection.sock or getattr(
                getattr(response.fp, "raw", None), "_sock", None
            )
            if sock:
                sock.settimeout(remaining)
            chunk = response.read1(16384)
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ValueError("response exceeds byte budget")
        return response.status, dict(response.getheaders()), bytes(data)
    finally:
        connection.close()


def load_pairs(path):
    data = sys.stdin.buffer.read() if path == Path("-") else path.read_bytes()
    return parse_pairs(data)


def parse_pairs(data):
    """Validate exactly the bytes that will be fingerprinted and frozen."""
    reader = csv.DictReader(
        io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True
    )
    fields = reader.fieldnames or []
    if len(fields) != len(set(fields)) or not {"question", "output"}.issubset(fields):
        raise ValueError(
            "CSV needs distinct column names including question and output"
        )
    pairs = []
    for case, row in enumerate(reader, 1):
        if None in row or None in row.values():
            raise ValueError(f"case {case} has the wrong number of fields")
        if not row["question"].strip() or not row["output"].strip():
            raise ValueError(f"case {case} needs a nonempty question and output")
        pairs.append((row["question"], row["output"]))
    if not pairs:
        raise ValueError("CSV has no cases")
    return pairs, hashlib.sha256(data).hexdigest()


def select_cases(selection, count):
    if selection == "all":
        return range(1, count + 1)
    cases = {}
    for part in selection.split(","):
        first, separator, last = part.strip().partition("-")
        if not first.isdecimal() or (separator and not last.isdecimal()):
            raise ValueError("use case numbers, inclusive ranges, or all")
        start, end = int(first), int(last or first)
        if not 1 <= start <= end <= count:
            raise ValueError(f"case range must be within 1-{count}")
        cases.update(dict.fromkeys(range(start, end + 1)))
    return list(cases)


def collect_answer(url, key, question, timeout):
    body = {
        "model": "daedalus",
        "messages": [{"role": "user", "content": question}],
        "stream": False,
    }
    try:
        status, headers, raw = wire(
            url, body, {"Authorization": "Bearer " + key}, timeout
        )
    except (OSError, ValueError, http.client.HTTPException) as exc:
        return {"error": type(exc).__name__}
    headers = {k.lower(): v for k, v in headers.items()}
    result = {"http_status": status, "run_id": headers.get("x-daedalus-run-id")}
    if status != 200:
        return {**result, "error": "application_http_error"}
    if not result["run_id"]:
        return {**result, "error": "missing_agent_run_id"}
    try:
        payload = json.loads(raw)
        choice = payload["choices"][0]
        answer = choice["message"]["content"]
        finish = choice["finish_reason"]
        if not isinstance(answer, str) or not answer.strip() or finish != "stop":
            return {**result, "error": "incomplete_answer"}
    except (ValueError, KeyError, IndexError, TypeError):
        return {**result, "error": "invalid_chat_completion"}
    # The app sums usage over every model call in the run and omits it when a
    # call did not report it. Cached input is a subset of prompt tokens.
    usage = payload.get("usage")
    if isinstance(usage, dict):
        details = usage.get("prompt_tokens_details")
        counts = {
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "cached_tokens": details.get("cached_tokens")
            if isinstance(details, dict)
            else None,
        }
        counts = {k: v for k, v in counts.items() if type(v) is int and v >= 0}
        if counts:
            result["usage"] = counts
    return {**result, "answer": answer}


def collect(args, pairs, digest):
    base = args.app_url.rstrip("/")
    if not endpoint(base).path.endswith("/v1"):
        raise ValueError("--app-url must be the application base URL ending in /v1")
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive")
    cases = select_cases(args.cases, len(pairs))
    key = secret(args.api_key_file)
    args.results.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Exclusive create keeps an earlier baseline intact, even on concurrent runs.
    fd = os.open(args.results, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as report:
        for case in cases:
            question, expected = pairs[case - 1]
            started = time.monotonic()
            result = collect_answer(
                base + "/chat/completions", key, question, args.timeout
            )
            record = {
                "dataset_sha256": digest,
                "case": case,
                "question": question,
                "expected": expected,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                **result,
            }
            if "answer" in result:
                record["exact_match"] = result["answer"] == expected
            report.write(json.dumps(record, ensure_ascii=False) + "\n")
            report.flush()
            if "error" in record:
                print(
                    f"Stopped at case {case}: {record['error']}. See the private results file.",
                    file=sys.stderr,
                )
                return 1
    print(f"Collected {len(cases)} answers for grading.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser(
        "inspect", help="validate and fingerprint CSV without network access"
    )
    inspect.add_argument("csv", type=Path)
    run = commands.add_parser("run", help="collect answers to the selected questions")
    run.add_argument("csv", type=Path)
    run.add_argument(
        "--expect-sha256", help="require this frozen CSV digest before submitting cases"
    )
    run.add_argument(
        "--cases", required=True, help="1-based record numbers, e.g. 1,4-6 or all"
    )
    run.add_argument("--app-url", required=True)
    run.add_argument("--api-key-file", required=True, type=Path)
    run.add_argument(
        "--results", required=True, type=Path, help="new private JSONL file"
    )
    run.add_argument("--timeout", type=int, default=180, help="per request, in seconds")
    args = parser.parse_args()
    try:
        pairs, digest = load_pairs(args.csv)
        if args.command == "inspect":
            print(f"{len(pairs)} cases, SHA-256 {digest}")
            return 0
        if args.expect_sha256 is not None and args.expect_sha256.lower() != digest:
            raise ValueError(f"CSV SHA-256 differs from the saved run (got {digest})")
        return collect(args, pairs, digest)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(2, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
