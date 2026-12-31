#!/usr/bin/env python3
"""Exercise built agent -> gateway -> synthetic judge/provider, without live traffic.

Run with Python 3.11+, --agent-binary, --gateway-binary and --routes. Both binaries
must run on the same host. Supports Chat and native Responses provider routes with
loopback endpoints. No credentials, private prompts, Redis, or Kubernetes access
are required.
"""

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
import tomllib
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from route_source import compose_routes, dump_routes

PLAN = '{"type":"clarify","message":"Which lights?"}'
# The gateway's own upstream retry default when a client sets no max_retries.
GATEWAY_RETRIES = 2
AGENT_RETRIES = 1


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def ready(url, process):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Fixture process exited before readiness")
        try:
            with urlopen(url + "/health", timeout=0.2):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError("Fixture readiness timed out")


def sse(events, named=False):
    return "".join(
        (f'event: {event["type"]}\n' if named else "") + f"data: {json.dumps(event)}\n\n"
        for event in events
    )


def chat_reply(body, malformed):
    """Return (content type, body, first stream event) for a Chat provider."""
    has_result = any(m["role"] == "tool" for m in body["messages"])
    wants_json = (body.get("response_format") or {}).get("type") == "json_object"
    message = {"role": "assistant", "content": PLAN if wants_json else "BOUNDARY_OK"}
    finish = "stop"
    if body.get("tools") and not has_result:
        message = {
            "role": "assistant",
            "tool_calls": [
                {
                    "index": 0,
                    "id": "call_clock",
                    "type": "function",
                    "function": {
                        "name": "current_datetime_tool",
                        "arguments": "{invalid" if malformed else "{}",
                    },
                }
            ],
        }
        finish = "tool_calls"
    usage = {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11}
    envelope = {"id": "chatcmpl-boundary", "created": 1, "model": body["model"]}
    if not body.get("stream"):
        for call in message.get("tool_calls", []):
            del call["index"]
        reply = {
            **envelope,
            "object": "chat.completion",
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": usage,
        }
        return "application/json", json.dumps(reply), None
    envelope["object"] = "chat.completion.chunk"
    opening = {
        **envelope,
        "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
    }
    events = [
        {**envelope, "choices": [{"index": 0, "delta": message, "finish_reason": None}]},
        {
            **envelope,
            "choices": [{"index": 0, "delta": {}, "finish_reason": finish}],
            "usage": usage,
        },
    ]
    return "text/event-stream", sse(events) + "data: [DONE]\n\n", sse([opening])


def responses_reply(body, malformed):
    """Return (content type, body, first stream event) for a Responses provider."""
    items = body["input"] if isinstance(body.get("input"), list) else []
    has_result = any(item.get("type") == "function_call_output" for item in items)
    text_format = (body.get("text") or {}).get("format") or {}
    text = PLAN if text_format.get("type") == "json_object" else "BOUNDARY_OK"
    use_tool = bool(body.get("tools")) and not has_result
    if use_tool:
        arguments = "{invalid" if malformed else "{}"
        item = {
            "id": "fc_boundary",
            "type": "function_call",
            "status": "completed",
            "call_id": "call_clock",
            "name": "current_datetime_tool",
            "arguments": arguments,
        }
    else:
        item = {
            "id": "msg_boundary",
            "type": "message",
            "role": "assistant",
            "status": "completed",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        }
    response = {
        # Reusing one ID across model changes falsely trips state ownership.
        "id": f"resp_{uuid4().hex}",
        "object": "response",
        "created_at": 1,
        "status": "completed",
        "model": body["model"],
        "output": [item],
        "usage": {"input_tokens": 10, "output_tokens": 1, "total_tokens": 11},
    }
    if not body.get("stream"):
        return "application/json", json.dumps(response), None
    created = {
        "type": "response.created",
        "response": {**response, "status": "in_progress", "output": []},
    }
    del created["response"]["usage"]
    events = [created]
    if use_tool:
        position = {"item_id": "fc_boundary", "output_index": 0}
        events += [
            {
                "type": "response.output_item.added",
                "output_index": 0,
                "item": {**item, "status": "in_progress", "arguments": ""},
            },
            {"type": "response.function_call_arguments.delta", **position, "delta": arguments},
            {
                "type": "response.function_call_arguments.done",
                **position,
                "arguments": arguments,
            },
        ]
    else:
        position = {"item_id": "msg_boundary", "output_index": 0, "content_index": 0}
        part = {"type": "output_text", "text": "", "annotations": []}
        events += [
            {
                "type": "response.output_item.added",
                "output_index": 0,
                "item": {**item, "status": "in_progress", "content": []},
            },
            {"type": "response.content_part.added", **position, "part": part},
            {"type": "response.output_text.delta", **position, "delta": text},
            {"type": "response.output_text.done", **position, "text": text},
            {"type": "response.content_part.done", **position, "part": {**part, "text": text}},
        ]
    events += [
        {"type": "response.output_item.done", "output_index": 0, "item": item},
        {"type": "response.completed", "response": response},
    ]
    for sequence, event in enumerate(events):
        event["sequence_number"] = sequence
    return "text/event-stream", sse(events, named=True), sse(events[:1], named=True)


def effort(payload):
    """Keep the wire location of each reasoning control when comparing requests."""
    template = payload.get("chat_template_kwargs") or {}
    return (
        payload.get("reasoning_effort"),
        (payload.get("reasoning") or {}).get("effort"),
        template.get("reasoning_effort"),
        template.get("reasoning_strength"),
    )


def tool_results(payload):
    """Call IDs of tool results in a Chat or Responses provider request."""
    if "messages" in payload:
        return [m["tool_call_id"] for m in payload["messages"] if m["role"] == "tool"]
    return [
        item["call_id"]
        for item in payload["input"]
        if isinstance(item, dict) and item.get("type") == "function_call_output"
    ]


def check(agent_binary, gateway_binary, routes_path):
    config = tomllib.loads(compose_routes(routes_path))
    stage = config["routes"]["stage"]
    classifier = stage.get("classifier", {})
    task_routing = classifier.get("classify_trigger") == "user_turn"
    if stage["type"] == "stage_router":
        if classifier or stage["picker"] != "efficient_first":
            raise ValueError("Stage fixtures require efficient_first without a classifier")
        fallback = stage["capable_target"]
    elif stage["type"] == "decision_api":
        fallback = stage["default_target"]
    else:
        raise ValueError("Expected stage_router or decision_api")

    def selected(choice):
        if classifier:
            return classifier["choices"][choice]["target"]
        return stage["efficient_target"]

    def judge_count(profile, attempts):
        if profile or not classifier:
            return 0
        return 1 if task_routing else attempts

    replies = {"openai_chat": chat_reply, "openai_responses": responses_reply}
    primary = config["targets"][selected("low")]
    progress = config["llm_clients"][primary["llm_client"]].get("dynamo_progress")
    check_missing = stage["type"] == "stage_router" and config["llm_clients"][
        primary["llm_client"]
    ].get("fallback_on_not_found")
    if any(c["format"] not in replies for c in config["llm_clients"].values()):
        raise ValueError("Synthetic peer supports Chat and Responses provider routes")
    state = {"providers": [], "judges": 0, "mode": "normal"}

    class Peer(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/v1/systemone":
                state["judges"] += 1
                if state["mode"] == "timeout":
                    time.sleep(0.2)
                probabilities = {
                    name: 0.0
                    for name in (
                        *classifier.get("choices", {}),
                        "uncertain",
                    )
                }
                choice = state.get("choice", "low")
                probabilities[choice] = 1.0
                data = json.dumps(
                    {
                        "model": classifier.get("baseten", {}).get("response_model", body["model"]),
                        "answers": {
                            "effort": {
                                "type": "choice",
                                "choice": choice,
                                "confidence": 1.0,
                                "probabilities": probabilities,
                            }
                        },
                        "usage": {"input_tokens": 10, "output_tokens": int("baseten" in classifier)},
                    }
                )
                content_type = "application/json"
            elif self.path in ("/v1/chat/completions", "/v1/responses"):
                state["providers"].append(body)
                state["call_ids"].append(self.headers.get("x-request-id"))
                if state["mode"] == "silent_start":
                    # Accept the request but withhold headers until the Agent
                    # cancels it. The next attempt gets a normal tool round.
                    state["mode"] = "normal"
                    self.connection.settimeout(12)
                    try:
                        self.connection.recv(1)
                    except (TimeoutError, ConnectionResetError):
                        pass
                    self.close_connection = True
                    return
                if state["mode"] == "missing_model" and body["model"] == primary["model"]:
                    self.send_error(404)
                    return
                if state["mode"] == "persistent_failure":
                    self.send_error(503)
                    return
                if state["mode"] == "upstream_failure":
                    state["mode"] = "normal"
                    self.send_error(503)
                    return
                reply = chat_reply if self.path.endswith("completions") else responses_reply
                content_type, data, opening = reply(body, state["mode"] == "malformed")
                if state["mode"] == "generation":
                    # Outlast both the five-second idle limit and the doubled
                    # post-tool allowance. Restart the count after the tool.
                    state["opted"].append(self.headers.get_all("x-daedalus-progress"))
                    counts = range(1, 7) if tool_results(body) else range(100, 103)
                    self.send_response(200)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.close_connection = True
                    try:
                        self.wfile.write(opening.encode())
                        for count in counts:
                            time.sleep(1.8)
                            frame = {"type": "daedalus.generation", "output_tokens": count}
                            self.wfile.write(sse([frame]).encode())
                        self.wfile.write(data.removeprefix(opening).encode())
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                    return
                if state["mode"] == "malformed":
                    state["mode"] = "normal"
                if state["mode"] == "midstream_abort":
                    # One complete event, then drop the connection without the
                    # terminating chunk: an upstream transport failure in-stream.
                    state["mode"] = "normal"
                    opening = opening.encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Transfer-Encoding", "chunked")
                    self.end_headers()
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(opening), opening))
                    self.wfile.flush()
                    time.sleep(0.05)
                    self.connection.shutdown(socket.SHUT_RDWR)
                    self.close_connection = True
                    return
            else:
                self.send_error(404)
                return
            data = data.encode()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    peer = ThreadingHTTPServer(("127.0.0.1", 0), Peer)
    thread = threading.Thread(target=peer.serve_forever, daemon=True)
    thread.start()
    processes = []
    try:
        with tempfile.TemporaryDirectory(
            prefix="daedalus-effort-boundary-"
        ) as directory:
            directory = Path(directory)
            base = f"http://127.0.0.1:{peer.server_port}/v1"
            fixture = deepcopy(config)
            for client in fixture["llm_clients"].values():
                client["base_url"] = base
                client.pop("extra_headers", None)
            if judge := fixture["routes"]["stage"].get("classifier"):
                judge.update(base_url=base, truncate_input=False, timeout_ms=100)
                if judge["model"] == "auto":
                    judge["model"] = "fixture-judge"
                if judge.get("max_input_tokens") == "auto":
                    judge["max_input_tokens"] = 16384
            routes = directory / "routes.toml"
            routes.write_text(dump_routes(fixture))
            gateway_port, agent_port = port(), port()
            gateway_url, agent_url = (
                f"http://127.0.0.1:{gateway_port}",
                f"http://127.0.0.1:{agent_port}",
            )
            # Canonical explicit levels match the current gateway inventory.
            model_profiles = list(config["targets"])
            workload = config["routes"]["autonomy"]
            agent_config = {
                "functions": {"current_datetime_tool": {"_type": "current_datetime"}},
                "llms": {
                    "main": {
                        "base_url": gateway_url + "/v1",
                        "model_name": "daedalus",
                        "api_type": "responses",
                        "api_key": "synthetic",
                        "max_retries": AGENT_RETRIES,
                        "request_timeout": 5,
                    }
                },
                "workflow": {
                    "_type": "daedalus_rust_agent",
                    "llm_name": "main",
                    "tools": ["current_datetime_tool"],
                    "model_profiles": model_profiles,
                },
            }
            path = directory / "agent.json"
            path.write_text(json.dumps(agent_config))
            env = {
                "PATH": os.environ.get("PATH", ""),
                "DAEDALUS_CONFIG_FILE": str(path),
                "DAEDALUS_PORT": str(agent_port),
                "DAEDALUS_INTERNAL_API_TOKEN": "fixture-internal",
                "DAEDALUS_MEMORY_MODE": "disabled",
                "DAEDALUS_PREPARATION": "rust",
                "DAEDALUS_AUTHORIZATION": "rust",
                "DAEDALUS_TOOL_EXECUTOR": "disabled",
                # A stale caller setting must never override Switchyard.
                "AUTONOMOUS_LLM_MODEL_MODEL": "daedalus/max",
                "AUTONOMOUS_LLM_MODEL_BASE_URL": "http://127.0.0.1:1/v1",
                "AUTONOMOUS_LLM_MODEL_API_KEY": "synthetic",
            }
            for client in [classifier, *config["llm_clients"].values()]:
                if client.get("api_key_env"):
                    env[client["api_key_env"]] = "synthetic"
            internal = {
                "Content-Type": "application/json",
                "x-daedalus-internal-token": "fixture-internal",
                "x-user-id": "synthetic-user",
            }
            with (directory / "process.log").open("w+") as log:

                def logged(*needles):
                    log.flush()
                    return [
                        line
                        for line in (directory / "process.log").read_text().splitlines()
                        if all(needle in line for needle in needles)
                    ]

                try:
                    for command, url in [
                        (
                            [
                                gateway_binary,
                                "--config",
                                str(routes),
                                "--host",
                                "127.0.0.1",
                                "--port",
                                str(gateway_port),
                            ],
                            gateway_url,
                        ),
                        ([agent_binary], agent_url),
                    ]:
                        process = subprocess.Popen(
                            command, env=env, stdout=log, stderr=subprocess.STDOUT
                        )
                        processes.append(process)
                        ready(url, process)

                    cases = [
                        *([(None, "missing_model")] if check_missing else []),
                        (None, "normal"),
                        (None, "autonomy"),
                        ("max", "autonomy"),
                        *[
                            (None, "classify_" + level)
                            for level in classifier.get("choices", {})
                            if level != "low"
                        ],
                        *[(level, "normal") for level in model_profiles],
                        *([(None, "timeout")] if classifier else []),
                        (None, "silent_start"),
                        *([("low", "generation")] if progress else []),
                        ("low", "upstream_failure"),
                        ("low", "midstream_abort"),
                        ("low", "persistent_failure"),
                        (None, "persistent_failure"),
                        ("low", "malformed"),
                        *[
                            (retired, "rejected")
                            for retired in (
                                "default",
                                "deep",
                                "deep_max",
                                "none",
                                "autonomy",
                                "hindsight_retain",
                                *(
                                    level
                                    for level in ("instant", "medium", "xhigh")
                                    if level not in model_profiles
                                ),
                            )
                        ],
                    ]
                    for index, (profile, mode) in enumerate(cases):
                        choice = mode.removeprefix("classify_") if mode.startswith("classify_") else "low"
                        if mode == "silent_start":
                            choice = "high"
                        state.update(
                            providers=[], call_ids=[], opted=[], judges=0, mode=mode, choice=choice
                        )
                        body = {
                            "stream": True,
                            "messages": [
                                {
                                    "role": "user",
                                    "content": "Read the clock once, then reply BOUNDARY_OK.",
                                }
                            ],
                        }
                        if profile is not None:
                            body["additional_props"] = {"model_profile": profile}
                        headers = dict(internal)
                        if mode == "autonomy":
                            headers["x-daedalus-execution-scope"] = "autonomy"
                            body["autonomy_task"] = {
                                "id": f"fixture-{index}",
                                "kind": "calendar_discovery",
                                "max_tool_calls": 5,
                            }
                        request = Request(
                            agent_url + "/v1/chat/completions",
                            data=json.dumps(body).encode(),
                            headers={
                                **headers,
                                "x-conversation-id": "shared-fixture-conversation",
                                "x-daedalus-request-id": f"fixture-{index}",
                            },
                        )
                        try:
                            with urlopen(request, timeout=15) as response:
                                text = response.read().decode()
                        except HTTPError as error:
                            text = error.read().decode()
                        if mode == "generation":
                            assert state["opted"] == [["1"], ["1"]], state["opted"]
                            assert "daedalus.generation" not in text
                        if mode == "rejected":
                            assert not state["providers"] and state["judges"] == 0, (
                                profile,
                                state,
                            )
                            assert '"finish_reason":"error"' in text, text
                            assert "Function Start:" not in text, text
                        elif mode == "persistent_failure":
                            # Retries multiply: each agent attempt is retried by
                            # the gateway, and the automatic route then tries
                            # its fallback target. Pin the combined bound.
                            assert '"finish_reason":"error"' in text, text
                            assert "Function Start:" not in text, text
                            targets = [profile or selected(choice)]
                            if profile is None and fallback not in targets:
                                targets.append(fallback)
                            expected = []
                            for target in targets:
                                client = config["llm_clients"][config["targets"][target]["llm_client"]]
                                expected.extend([target] * (1 + client.get("max_retries", GATEWAY_RETRIES)))
                            expected *= 1 + AGENT_RETRIES
                            assert len(state["providers"]) == len(expected), (
                                profile,
                                len(state["providers"]),
                                len(expected),
                            )
                            assert state["judges"] == judge_count(profile, 1 + AGENT_RETRIES), state
                            for payload, target in zip(state["providers"], expected, strict=True):
                                assert payload["model"] == config["targets"][target]["model"]
                                assert effort(payload) == effort(config["targets"][target]["extra_body"])
                        elif mode == "malformed":
                            # A completed provider reply with invalid tool JSON is
                            # rejected before execution; it is not a transport retry.
                            assert '"finish_reason":"error"' in text, text
                            assert "Function Start:" not in text, text
                            assert len(state["providers"]) == 1 and state["judges"] == 0
                        else:
                            assert (
                                "BOUNDARY_OK" in text
                                and '"finish_reason":"stop"' in text
                            ), (profile, mode, text)
                            assert (
                                text.count("Function Start: current_datetime_tool") == 1
                            ), text
                            failed = mode in ("upstream_failure", "midstream_abort", "silent_start")
                            target = fallback if mode == "timeout" else profile or selected(choice)
                            if mode == "autonomy":
                                target = workload["target"]
                            expected = [target] * (3 if failed else 2)
                            if mode == "missing_model":
                                # Stage re-evaluates after the tool result. Both requests
                                # should try the local worker once before switching.
                                expected = [target, fallback] * 2
                            for payload, target in zip(state["providers"], expected, strict=True):
                                assert (
                                    payload["model"]
                                    == config["targets"][target]["model"]
                                )
                                assert effort(payload) == effort(
                                    config["targets"][target]["extra_body"]
                                )
                            judges = 0 if mode == "autonomy" else judge_count(
                                profile, 2 + int(mode == "silent_start")
                            )
                            assert state["judges"] == judges, state
                            assert tool_results(state["providers"][-1]) == ["call_clock"], (
                                state["providers"][-1]
                            )
                        if mode == "silent_start":
                            assert len(logged(
                                "model_retry_scheduled", f"fixture-{index}",
                                '"error_kind":"inactivity_timeout"', '"received_item":false',
                            )) == 1, logged("model_retry_scheduled", f"fixture-{index}")
                        if mode == "midstream_abort":
                            # The gateway reports the lost upstream connection as
                            # an in-stream error; the agent retries only its
                            # transport envelope, as a new logical call.
                            assert len(
                                logged(
                                    "model_retry_scheduled",
                                    f"fixture-{index}",
                                    '"error_kind":"upstream_transport"',
                                )
                            ) == 1, logged("model_retry_scheduled", f"fixture-{index}")
                        expected_ids = []
                        run_id = f"fixture-{index}".encode()
                        # The gateway retries a failed upstream request under
                        # the caller's ID; only an agent attempt gets a new one.
                        logical_calls = len(state["providers"]) - (
                            1 if mode == "upstream_failure" else 0
                        )
                        repeats = 1
                        if mode == "missing_model":
                            logical_calls = 2
                            repeats = 2
                        elif mode == "persistent_failure":
                            logical_calls = 1 + AGENT_RETRIES
                            repeats = len(state["providers"]) // logical_calls
                        for attempt in range(1, logical_calls + 1):
                            expected_ids.append(
                                "dc-"
                                + hashlib.sha256(
                                    b"daedalus-model-call-v1"
                                    + len(run_id).to_bytes(8, "big")
                                    + run_id
                                    + attempt.to_bytes(8, "big")
                                ).hexdigest()
                            )
                        wire_ids = (
                            expected_ids[:1] + expected_ids
                            if mode == "upstream_failure"
                            else [call_id for call_id in expected_ids for _ in range(repeats)]
                        )
                        assert state["call_ids"] == wire_ids, state["call_ids"]
                        for call_id in expected_ids:
                            # The same ID occurs in backend model_call_started and gateway spans.
                            assert len(logged(call_id, "model_call_started")) == 1
                            assert logged(call_id, "libsy.run"), call_id
                        print(
                            json.dumps(
                                {
                                    "profile": profile,
                                    "mode": mode,
                                    "provider_calls": len(state["providers"]),
                                    "classifier_calls": state["judges"],
                                    "passed": True,
                                }
                            ),
                            flush=True,
                        )

                    # A stateless streaming Chat forward on the automatic route:
                    # JSON mode and correlation survive either provider transport.
                    state.update(providers=[], call_ids=[], judges=0, mode="normal", choice="low")
                    request = Request(
                        agent_url + "/internal/autonomy/plan",
                        data=json.dumps(
                            {
                                "instructions": "Use the game scene at kickoff.",
                                "context": {"settings": {}},
                            }
                        ).encode(),
                        headers=internal,
                    )
                    try:
                        with urlopen(request, timeout=15) as response:
                            content_type = response.headers.get("Content-Type", "")
                            text = response.read().decode()
                    except HTTPError as error:
                        raise AssertionError(
                            ("autonomy_plan", error.code, error.read().decode(), state)
                        ) from error
                    assert content_type.startswith("text/event-stream"), content_type
                    events = [json.loads(line[6:]) for line in text.splitlines()
                              if line.startswith("data: {")]
                    choices = [choice for event in events for choice in event.get("choices", [])]
                    assert any(c.get("finish_reason") == "stop" for c in choices), choices
                    content = "".join(c.get("delta", {}).get("content") or "" for c in choices)
                    assert json.loads(content) == json.loads(PLAN)
                    assert "data: [DONE]" in text
                    assert len(state["providers"]) == 1 and state["judges"] == judge_count(None, 1), state
                    payload = state["providers"][0]
                    assert payload.get("stream") is True, payload
                    target = selected("low")
                    assert payload["model"] == config["targets"][target]["model"]
                    assert effort(payload) == effort(config["targets"][target]["extra_body"])
                    assert (
                        payload.get("response_format")
                        or (payload.get("text") or {}).get("format")
                    ) == {"type": "json_object"}, payload
                    (call_id,) = state["call_ids"]
                    assert re.fullmatch(r"dc-[0-9a-f]{64}", call_id or ""), call_id
                    assert len(
                        logged(call_id, "model_forward_started", '"origin":"autonomy_plan"')
                    ) == 1
                    assert logged(call_id, "libsy.run"), call_id
                    print(
                        json.dumps(
                            {
                                "profile": None,
                                "mode": "autonomy_plan",
                                "provider_calls": 1,
                                "classifier_calls": state["judges"],
                                "passed": True,
                            }
                        ),
                        flush=True,
                    )
                except Exception:
                    log.flush()
                    log.seek(0)
                    print(log.read()[-12000:])  # Synthetic fixture logs only.
                    raise
                finally:
                    for process in reversed(processes):
                        process.terminate()
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=5)
    finally:
        peer.shutdown()
        peer.server_close()
        thread.join(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent-binary", required=True)
    parser.add_argument("--gateway-binary", required=True)
    parser.add_argument("--routes", type=Path, required=True)
    args = parser.parse_args()
    check(
        str(Path(args.agent_binary).resolve()),
        str(Path(args.gateway_binary).resolve()),
        args.routes,
    )
