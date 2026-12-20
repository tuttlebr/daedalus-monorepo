"""Regression checks for withheld references, ambiguous grading and route failures."""

import json
import shutil
import stat
import subprocess  # nosec B404
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import run_pairs


class PairCollectionTests(unittest.TestCase):
    def test_standalone_runner_inspects_stdin_without_a_sibling_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            script = shutil.copy(run_pairs.__file__, directory)
            result = subprocess.run(  # nosec B603
                [sys.executable, "-I", script, "inspect", "-"],
                input="question,output\nQ,A\n",
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("1 cases, SHA-256", result.stdout)

    def test_transport_never_follows_redirects_or_reads_unbounded_bodies(self):
        with patch.object(run_pairs.http.client, "HTTPSConnection") as connect:
            conn = connect.return_value
            response = conn.getresponse.return_value
            response.status = 307
            response.getheaders.return_value = [("Location", "https://other.example")]
            response.read1.side_effect = [b""]
            status, _, _ = run_pairs.wire("https://app.example/v1", {}, {}, 2)
            self.assertEqual(status, 307)
            conn.request.assert_called_once()
            conn.close.assert_called_once()
            response.read1.side_effect = [b"x" * (run_pairs.MAX_BYTES + 1)]
            with self.assertRaises(ValueError):
                run_pairs.wire("https://app.example/v1", {}, {}, 2)
            self.assertEqual(conn.close.call_count, 2)

    def test_rejects_unsafe_inputs(self):
        for bad in ("https://u:p@app.example/v1", "https://app.example/v1?q=x"):
            with self.assertRaises(ValueError):
                run_pairs.endpoint(bad)
        with tempfile.TemporaryDirectory() as directory:
            key = Path(directory) / "key"
            key.write_text("fixture")
            key.chmod(0o640)
            with self.assertRaises(ValueError):
                run_pairs.secret(key)

    def test_rerun_checks_frozen_digest_before_collecting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataset = root / "cases.csv"
            dataset.write_text("question,output\nFirst?,One\nSecond?,Two\n")
            _, digest = run_pairs.load_pairs(dataset)
            command = [
                "run_pairs.py",
                "run",
                str(dataset),
                "--expect-sha256",
                digest,
                "--cases",
                "2",
                "--app-url",
                "http://localhost/v1",
                "--api-key-file",
                str(root / "key"),
                "--results",
                str(root / "out"),
            ]
            with (
                patch.object(sys, "argv", command),
                patch.object(run_pairs, "collect", return_value=0) as collect,
            ):
                self.assertEqual(run_pairs.main(), 0)
                self.assertEqual(collect.call_args.args[2], digest)
                collect.reset_mock()
                dataset.write_text("question,output\nSecond?,Two\nFirst?,One\n")
                with self.assertRaises(SystemExit) as stopped:
                    run_pairs.main()
                self.assertEqual(stopped.exception.code, 2)
                collect.assert_not_called()

    def test_only_questions_leave_the_evaluator(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataset = root / "cases.csv"
            dataset.write_bytes(
                b'\xef\xbb\xbfquestion,output\r\n"Name the book, please.\nGive its title.",Atlas\r\n'
                b"When?,Monday\r\n"
            )
            pairs, digest = run_pairs.load_pairs(dataset)
            keyfile = root / "key"
            keyfile.write_text("fixture-token")
            keyfile.chmod(0o600)
            args = Namespace(
                app_url="http://localhost/v1",
                api_key_file=keyfile,
                cases="1,1-2",
                results=root / "results.jsonl",
                timeout=2,
            )
            response = json.dumps(
                {
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"content": "It was Atlas."},
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 150,
                        "completion_tokens": 7,
                        "total_tokens": 157,
                        "prompt_tokens_details": {"cached_tokens": 100},
                    },
                }
            ).encode()
            with patch.object(
                run_pairs,
                "wire",
                side_effect=[
                    (200, {"X-Daedalus-Run-ID": "fixture-id"}, response),
                    (200, {}, response),
                ],
            ) as wire:
                self.assertEqual(run_pairs.collect(args, pairs, digest), 1)
                self.assertEqual(wire.call_count, 2)
                for call, (question, _) in zip(wire.call_args_list, pairs, strict=True):
                    self.assertEqual(
                        call.args,
                        (
                            "http://localhost/v1/chat/completions",
                            {
                                "model": "daedalus",
                                "stream": False,
                                "messages": [{"role": "user", "content": question}],
                            },
                            {"Authorization": "Bearer fixture-token"},
                            2,
                        ),
                    )
                with self.assertRaises(FileExistsError):
                    run_pairs.collect(args, pairs, digest)
                self.assertEqual(wire.call_count, 2)

            self.assertEqual(stat.S_IMODE(args.results.stat().st_mode), 0o600)
            content = args.results.read_text()
            self.assertNotIn("fixture-token", content)
            first, second = map(json.loads, content.splitlines())
            self.assertEqual(first["expected"], "Atlas")
            self.assertEqual(first["answer"], "It was Atlas.")
            self.assertFalse(first["exact_match"])
            self.assertEqual(
                first["usage"],
                {"prompt_tokens": 150, "completion_tokens": 7, "cached_tokens": 100},
            )
            self.assertEqual(second["error"], "missing_agent_run_id")
            self.assertNotIn("exact_match", second)
            self.assertNotIn("usage", second)

    def test_usage_is_recorded_only_as_reported(self):
        answer = {"finish_reason": "stop", "message": {"content": "Done."}}
        for usage, expected in [
            (None, None),
            (
                {"prompt_tokens": 12, "completion_tokens": 3},
                {"prompt_tokens": 12, "completion_tokens": 3},
            ),
            ({"prompt_tokens": "12", "prompt_tokens_details": None}, None),
            ({"prompt_tokens": True, "completion_tokens": -1}, None),
        ]:
            body = {"choices": [answer]} | ({} if usage is None else {"usage": usage})
            with (
                self.subTest(usage=usage),
                patch.object(
                    run_pairs,
                    "wire",
                    return_value=(
                        200,
                        {"X-Daedalus-Run-ID": "fixture-id"},
                        json.dumps(body).encode(),
                    ),
                ),
            ):
                result = run_pairs.collect_answer("http://localhost/v1", "k", "Q?", 2)
                self.assertEqual(result["answer"], "Done.")
                self.assertEqual(result.get("usage"), expected)

    def test_invalid_selection_or_csv_is_caught_before_submission(self):
        for selection in ["0", "2-1", "1,9", "", "all,2"]:
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                run_pairs.select_cases(selection, 3)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            for text in [
                "question,output\n",
                "question,output\nx,\n",
                "question,output\nx,y,z\n",
                "question,question,output\nx,y,z\n",
            ]:
                with self.subTest(text=text), self.assertRaises(ValueError):
                    path.write_text(text)
                    run_pairs.load_pairs(path)


if __name__ == "__main__":
    unittest.main()
