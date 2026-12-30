"""Offline captures with synthetic events from the Agent and Switchyard."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import summarize_runs

ATTEMPT = "dc-" + "a" * 64
OTHER = "dc-" + "b" * 64


def event(name, run="private-run", **fields):
    return json.dumps(
        {"level": "INFO", "span": {"run_id": run}, "fields": {"event": name, **fields}}
    ).replace("INFO", "\x1b[32mINFO\x1b[0m")


class RunSummaryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.manifest = {"gaps": [], "commands": [], "pods": []}

    def log(self, container, records, mode="current", code=0):
        pod = {
            "backend": "daedalus-backend-a",
            "switchyard": "switchyard-a",
            "autonomous-agent": "daedalus-autonomous-agent-a",
        }[container]
        label = f"{pod}--{container}--{mode}"
        self.manifest["pods"].append({"name": pod})
        self.manifest["commands"].append({"label": label, "exit_code": code})
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        (self.root / f"{label}.stdout").write_text(
            "".join(f"2026-12-01T00:00:00Z {row}\n" for row in records)
        )

    def test_served_tiers_use_matched_success_summaries_without_a_classifier(self):
        self.log("backend", [
            event("run_started"),
            event("model_call_started", correlation_id=ATTEMPT),
            event("model_call_started", correlation_id=OTHER),
            event("run_finished", outcome="completed"),
        ])
        self.log("switchyard", [
            f'algorithm="stage_router" correlation_id="{ATTEMPT}" target=low',
            f'status=200 selected_model="high" correlation_id="{ATTEMPT}" error="selected_model=max"',
            f'status=503 selected_model=low correlation_id="{OTHER}"',
            f'status=200 selected_model=max correlation_id="dc-{"c" * 64}"',
        ])
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["gateway_2xx_targets"], {"high": 1})

    def test_worker_calls_join_by_attempt_and_share_ambiguity_checks_with_local_calls(self):
        self.log("backend", [
            event("run_started"),
            event("worker_model_call", correlation_id=ATTEMPT, model_call=1),
            event("worker_model_call", correlation_id=OTHER, model_call=2),
            event("run_finished", outcome="completed"),
            event("run_started", run="local"),
            event("model_call_started", run="local", correlation_id=OTHER),
            event("run_finished", run="local", outcome="failed"),
        ])
        self.log("switchyard", [
            f'status=200 selected_model=low correlation_id="{ATTEMPT}"',
            f'status=200 selected_model=high correlation_id="{OTHER}"',
        ])
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["gateway_attempts"], {"http_200": 1, "ambiguous": 2})
        self.assertEqual(report["gateway_2xx_targets"], {"low": 1})
        self.assertEqual(report["events_in_paired_runs"]["worker_model_call"], 2)

    def test_gateway_200_does_not_mask_failed_agent_or_disclose_content(self):
        self.log(
            "backend",
            [
                event("run_started"),
                event("model_call_started", correlation_id=ATTEMPT),
                event("model_retry_scheduled"),
                event("model_call_started", correlation_id=OTHER),
                event("run_failed", error_kind="json", reason="private-body"),
                event("run_finished", outcome="failed", elapsed_ms=99),
            ],
        )
        self.log(
            "switchyard",
            [
                f'status=200 correlation_id="{ATTEMPT}" error="private-body"',
                f'status=400 correlation_id="{OTHER}f"',
                f'status=401 error=private correlation_id="{OTHER}"',
            ],
        )
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["outcomes"], {"failed": 1})
        self.assertEqual(report["elapsed_ms"]["failed"]["median"], 99)
        self.assertEqual(report["run_failure_signals"], {"json": 1})
        self.assertEqual(report["events_in_paired_runs"]["model_retry_scheduled"], 1)
        self.assertEqual(
            report["gateway_attempts"],
            {
                "http_200": 1,
                "unmatched": 1,
                "2xx_attempts_in_failed_runs": 1,
            },
        )
        for text in ("private", ATTEMPT, OTHER):
            self.assertNotIn(text, json.dumps(report))

    def test_tool_errors_approvals_and_run_outcomes_are_distinct(self):
        self.log(
            "backend",
            [
                event("run_started"),
                event("tool_call_finished", is_error=True, approval_required=True),
                json.dumps(
                    {
                        "fields": {
                            "event": "tool_call_finished",
                            "is_error": True,
                            "run_id": "private-run",
                        }
                    }
                ),
                event("run_finished", outcome="completed"),
                event("run_started", "second"),
                event("run_finished", "second", outcome="cancelled", elapsed_ms=5),
            ],
        )
        self.log(
            "backend",
            [
                event("run_started", "old"),
                event("run_finished", "old", outcome="disconnected"),
            ],
            mode="previous",
        )
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["paired_runs"], 3)
        self.assertEqual(report["outcomes"], {"completed": 1, "cancelled": 1, "disconnected": 1})
        self.assertEqual(
            report["events_in_paired_runs"], {"tool_call_finished": 2, "tool_error_receipts": 1}
        )
        self.assertNotIn("completed", report["elapsed_ms"])

    def test_completed_briefings_keep_recovery_signals_without_free_text(self):
        self.log(
            "backend",
            [
                event("run_started"),
                event("briefing_renderer_retry", reason="private-reason"),
                event("briefing_text_fallback", call_shape="wrong_tool"),
                event("run_finished", outcome="completed"),
                event("run_started", "other"),
                event("briefing_envelope_normalized", "other"),
                event("briefing_forecast_fallback", "other"),
                event("briefing_text_fallback", "other", call_shape="private-tool"),
                event("run_finished", "other", outcome="completed"),
                event("run_started", "partial"),
                event("briefing_text_fallback", "partial", call_shape="multiple"),
            ],
        )
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["outcomes"], {"completed": 2})
        self.assertEqual(
            report["events_in_paired_runs"],
            {
                "briefing_renderer_retry": 1,
                "briefing_text_fallback": 2,
                "briefing_renderer_wrong_tool": 1,
                "briefing_envelope_normalized": 1,
                "briefing_forecast_fallback": 1,
            },
        )
        self.assertNotIn("private", json.dumps(report))

    def test_preview_headers_are_separate_from_agent_runs_and_direct_forwards(self):
        self.log("backend", [
            event("model_forward_started", None, origin="autonomy_plan", correlation_id=ATTEMPT),
            event("model_forward_responded", None, correlation_id=ATTEMPT, http_status=200),
            event("model_forward_started", None, origin="direct_model", correlation_id=OTHER),
            event("model_forward_failed", None, correlation_id=OTHER),
        ])
        self.log("switchyard", [
            f'status=200 correlation_id="{ATTEMPT}" selected_model="low"',
            f'status=500 correlation_id="{OTHER}"',
        ])
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["paired_runs"], 0)
        self.assertEqual(report["gateway_attempts"], {})
        self.assertEqual(report["automation_previews"], {
            "starts": 1, "backend": {"http_200": 1}, "gateway": {"http_200": 1},
            "gateway_2xx_targets": {"low": 1},
        })
        self.assertNotIn(ATTEMPT, json.dumps(report))

    def test_unmatched_and_ambiguous_forwards_do_not_imply_success(self):
        started = event("model_forward_started", None, origin="autonomy_plan", correlation_id=ATTEMPT)
        self.log("backend", [
            started, started,
            event("model_forward_responded", None, correlation_id=ATTEMPT, http_status=200),
            event("model_forward_started", None, origin="autonomy_plan", correlation_id=OTHER),
            event("model_forward_failed", None, correlation_id=OTHER, error="private"),
            event("model_forward_started", None, origin="autonomy_plan"),
        ])
        self.log("switchyard", [f'status=200 correlation_id="{ATTEMPT}"'])
        report = summarize_runs.summarize(self.root)
        previews = report["automation_previews"]
        self.assertEqual(previews["starts"], 4)
        self.assertEqual(previews["backend"], {"ambiguous": 2, "failed": 1, "unmatched": 1})
        self.assertEqual(previews["gateway"], {"ambiguous": 2, "unmatched": 2})
        self.assertEqual(previews["gateway_2xx_targets"], {})
        self.assertNotIn("private", json.dumps(report))

    def test_verification_counts_only_paired_runs_without_exposing_payloads(self):
        self.log("backend", [
            event("run_started"),
            event("autonomy_verification_needed", services=2, rounds=3, note="private"),
            event("run_finished", outcome="failed"),
            event("autonomy_verification_needed", "unpaired"),
        ])
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["events_in_paired_runs"], {"autonomy_verification_needed": 1})
        self.assertEqual(report["outcomes"], {"failed": 1})
        self.assertNotIn("private", json.dumps(report))

    def test_worker_commit_preserves_partial_results_without_exposing_identifiers(self):
        key = "run_" + "1" * 32
        other = "run_" + "2" * 32
        self.log("backend", [
            event("run_started", key),
            event("autonomy_report_revised", key),
            event("run_finished", key, outcome="completed"),
        ])
        def commit(run, status):
            return (
                f"[autonomy] run_committed kind=automation status={status} "
                f"mutation_attempted=False backend_run={run}"
            )
        self.log("autonomous-agent", [
            commit(key, "partial"), commit(other, "failed"), commit(other, "failed"),
            commit(key, "private"), "private" + commit(key, "partial"),
        ])
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["outcomes"], {"completed": 1})
        self.assertEqual(report["events_in_paired_runs"], {"autonomy_report_revised": 1})
        self.assertEqual(report["worker_commits"], {"partial": 1})
        self.assertEqual(report["worker_backend_pairs"], {"completed_to_partial": 1})
        self.assertEqual(report["coverage"]["ambiguous_worker_commits"], 1)
        for secret in ("private", key, other):
            self.assertNotIn(secret, json.dumps(report))

    def test_duplicate_ids_are_not_joined(self):
        self.log(
            "backend",
            [
                event("run_started"),
                event("model_call_started", correlation_id=ATTEMPT),
                event("model_call_started", correlation_id=ATTEMPT),
                event("model_call_started", correlation_id=OTHER),
                event("run_finished", outcome="completed"),
            ],
        )
        self.log(
            "switchyard",
            [
                f'status=200 correlation_id="{ATTEMPT}"',
                f'status=200 correlation_id="{OTHER}"',
                f'status=500 correlation_id="{OTHER}"',
            ],
        )
        report = summarize_runs.summarize(self.root)
        self.assertEqual(report["gateway_attempts"], {"ambiguous": 3})

    def test_partial_and_undecodable_evidence_does_not_establish_completion(self):
        self.manifest["gaps"].append("private truncation detail")
        self.log(
            "backend",
            [
                "private truncated record",
                event("run_started", "first"),
                event("run_finished", "second", outcome="completed"),
                event("run_started"),
                event("run_started"),
                event("run_finished", outcome="failed"),
            ],
        )
        self.log(
            "backend",
            [event("run_finished", "first", outcome="completed")],
            mode="previous",
            code=1,
        )
        stdout = io.StringIO()
        with (
            patch.object(sys, "argv", ["summary", str(self.root)]),
            contextlib.redirect_stdout(stdout),
        ):
            self.assertEqual(summarize_runs.main(), 2)
        self.assertNotIn("private", stdout.getvalue())
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["paired_runs"], 0)
        self.assertEqual(
            report["coverage"],
            {
                "backend_logs": 1,
                "switchyard_logs": 0,
                "capture_gaps": 1,
                "unavailable_logs": 1,
                "partial_runs": 2,
                "ambiguous_runs": 1,
                "undecoded_lines": 1,
            },
        )


if __name__ == "__main__":
    unittest.main()
