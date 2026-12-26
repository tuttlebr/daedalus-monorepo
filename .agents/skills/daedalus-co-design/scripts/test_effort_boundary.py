"""Check the reasoning controls observed by the synthetic provider."""

import json
import os
import tempfile
import threading
import tomllib
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import co_design_loop as loop
from check_effort_boundary import effort, responses_reply


def sandbox_receipt(timed_out):
    """Use the Python adapter's export that the Rust parity tests also consume."""
    path = loop.ROOT / "submodules/daedalus-agent/builder/runtime/tests/fixtures/llm-sandbox.json"
    for case in json.loads(path.read_text())["validation"]:
        if case["kind"] != "execution":
            continue
        data = case["expected"].get("ok")
        if data and data["timedOut"] is timed_out and not data["truncated"] and data["exitCode"] == 0:
            text = case["expected"]["render"]["ok"]
            return text if isinstance(text, str) else "".join(text["$string_parts"])
    raise AssertionError(f"Missing sandbox execution fixture with timedOut={timed_out}")


class EffortBoundaryTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("SWITCHYARD_TEST_BINARY"), "requires built gateway")
    def test_blended_stage_consumes_exported_sandbox_receipts(self):
        requests = []

        class Provider(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, body))
                if self.path != "/v1/responses":
                    self.send_error(400)
                    return
                content_type, data, _ = responses_reply(body, malformed=False)
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.end_headers()
                self.wfile.write(data.encode())

        source = loop.compose_routes(loop.ROOT / "submodules/daedalus-switchyard/routes_blended.toml")
        targets = tomllib.loads(source)["targets"]
        peer = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        self.addCleanup(peer.server_close)
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, timeout=2)
        self.addCleanup(peer.shutdown)
        base = f"http://127.0.0.1:{peer.server_port}/v1"
        config = loop.sandbox_routes(source, base, base)
        headers = {"x-switchyard-session-id": "sandbox-recovery"}
        receipts = {key: sandbox_receipt(key) for key in (False, True)}
        with tempfile.TemporaryDirectory() as tmp:
            with loop.gateway(os.environ["SWITCHYARD_TEST_BINARY"], config, Path(tmp), loop.Budget(3, 25)) as url:
                for timed_out, expected in [(False, "low"), (True, "high"), (False, "low")]:
                    items = [{"role": "user", "content": "Check both commands."}]
                    for i in range(2):
                        items.extend([
                            {"type": "function_call", "name": "llm_sandbox_tool", "call_id": str(i),
                             "arguments": json.dumps({"operation": "execute", "argv": ["printf", str(i)]})},
                            {"type": "function_call_output", "call_id": str(i), "output": receipts[timed_out]},
                        ])
                    body = {"model": "daedalus", "stream": True, "input": items}
                    status, response_headers, data = loop.wire(url + "/responses", body, headers, 5)
                    self.assertEqual(status, 200)
                    headers_by_name = {k.lower(): v for k, v in response_headers.items()}
                    self.assertEqual(headers_by_name["x-model-router-selected-model"], expected)
                    self.assertIn(b"response.completed", data)
                    [(path, sent)] = requests
                    self.assertEqual(path, "/v1/responses")
                    # The test relay replaces upstream model names with public aliases.
                    self.assertEqual(sent["model"], "daedalus/" + expected)
                    target = targets[expected]
                    if expected == "low":
                        self.assertEqual(target["llm_client"], "local")
                    self.assertEqual(sent.get("provider"), target["extra_body"].get("provider"))
                    self.assertEqual(effort(sent), effort(target["extra_body"]))
                    requests.clear()

    def test_muse_strengths_are_distinct_from_each_other_and_the_default(self):
        strengths = [
            effort({"chat_template_kwargs": {"reasoning_strength": value}})
            for value in ("low", "high", "xhigh")
        ]
        self.assertEqual(len(set(strengths + [effort({})])), 4)

    def test_provider_fields_cannot_substitute_for_template_controls(self):
        controls = [
            {"reasoning_effort": "high"},
            {"reasoning": {"effort": "high"}},
            {"chat_template_kwargs": {"reasoning_effort": "high"}},
            {"chat_template_kwargs": {"reasoning_strength": "high"}},
        ]
        self.assertEqual(len({effort(payload) for payload in controls}), len(controls))
        for payload in controls:
            with self.subTest(payload=payload):
                self.assertNotEqual(effort(payload), effort({}))
                self.assertEqual(effort(payload), effort({**payload, "stream": True}))


if __name__ == "__main__":
    unittest.main()
