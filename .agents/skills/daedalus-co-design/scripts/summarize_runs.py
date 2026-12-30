#!/usr/bin/env python3
"""Summarize one capture_runtime directory offline. Print only aggregate counts and timings."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ANSI = re.compile(r"\x1b\[[0-9;]*m")
# The Agent hashes each run ID and model-call number into a distinct attempt ID.
CORRELATION = re.compile(r'\bcorrelation_id="(dc-[0-9a-f]{64})"')
STATUS = re.compile(r"\bstatus=([1-5][0-9]{2})\b")
SERVED = re.compile(r'\bselected_model="?(low|high|max|medium|xhigh|instant)"?(?=\s|$)')
OUTCOMES = ("completed", "failed", "cancelled", "disconnected")
FAILURES = (
    "application",
    "connect",
    "context_length_exceeded",
    "decode",
    "http_status",
    "inactivity_timeout",
    "json",
    "malformed_tool_arguments",
    "provider_response",
    "timeout",
    "transport",
    "upstream_transport",
)
MODEL_ATTEMPTS = ("model_call_started", "worker_model_call")
SIGNALS = (
    *MODEL_ATTEMPTS,
    "autonomy_verification_needed",
    "autonomy_summary_recovered",
    "autonomy_report_revised",
    "model_retry_scheduled",
    "model_call_failed",
    "model_frame_rejected",
    "briefing_renderer_retry",
    "briefing_text_fallback",
    "briefing_forecast_fallback",
    "briefing_envelope_normalized",
    "briefing_edition_decoded",
    "tool_call_finished",
    "tool_call_failed",
    "tool_batch_rejected",
    "progress_without_tool_call",
)


def lines(directory, manifest, prefix, container, coverage):
    """Read successful current and previous log requests from this capture only."""
    missing = {p["name"] for p in manifest["pods"] if p["name"].startswith(prefix)}
    pattern = re.compile(rf"([a-z0-9.-]+)--{container}--(current|previous)")
    for command in manifest["commands"]:
        label = command["label"]
        match = pattern.fullmatch(label)
        if not match or not match[1].startswith(prefix):
            continue
        path = directory / f"{label}.stdout"
        if command["exit_code"] or not path.is_file() or path.is_symlink():
            coverage["unavailable_logs"] += 1
            continue
        coverage[f"{container}_logs"] += 1
        with path.open(errors="replace") as stream:
            for line in stream:
                missing.discard(match[1])
                # kubectl --timestamps prefixes each record, including JSON messages.
                yield ANSI.sub("", line.partition(" ")[2])
    if missing:
        coverage[f"{container}_pods_without_matching_logs"] = len(missing)


def gateway_result(attempt, gateway, attempts):
    """Require one start and one Switchyard summary for the same opaque ID."""
    statuses = gateway.get(attempt, []) if isinstance(attempt, str) else []
    if not statuses:
        return "unmatched", None
    if len(statuses) > 1 or attempts[attempt] != 1:
        return "ambiguous", None
    status, served = statuses[0]
    return f"http_{status}", served if 200 <= status < 300 else None


def preview_summary(starts, responses, gateway, attempts):
    # Stateless forwards report response headers. The frontend still has to
    # receive the stream, validate the plan and handle an explicit save.
    backend, joins, targets = Counter(), Counter(), Counter()
    for attempt in starts:
        status, served = gateway_result(attempt, gateway, attempts)
        joins[status] += 1
        if served:
            targets[served] += 1
        results = responses.get(attempt, [])
        if not results:
            backend["unmatched"] += 1
        elif len(results) != 1 or attempts[attempt] != 1:
            backend["ambiguous"] += 1
        else:
            backend[results[0]] += 1
    return {"starts": len(starts), "backend": backend, "gateway": joins, "gateway_2xx_targets": targets}


COMMIT = re.compile(
    r"\[autonomy\] run_committed kind=[a-z_]+ "
    r"status=(completed|partial|failed|uncertain|deferred) "
    r"mutation_attempted=(?:False|True) backend_run=(run_[0-9a-f]{32})"
)


def worker_summary(directory, manifest, coverage, paired):
    commits = defaultdict(list)
    for line in lines(directory, manifest, "daedalus-autonomous-", "autonomous-agent", coverage):
        match = COMMIT.fullmatch(line.rstrip())
        if match:
            commits[match[2]].append(match[1])
    outcomes, pairs = Counter(), Counter()
    for run, results in commits.items():
        if len(results) != 1:
            coverage["ambiguous_worker_commits"] += 1
            continue
        outcomes[results[0]] += 1
        if run in paired:
            pairs[f"{paired[run]}_to_{results[0]}"] += 1
        else:
            coverage["unpaired_worker_commits"] += 1
    return outcomes, pairs


def summarize(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    coverage = Counter(capture_gaps=len(manifest["gaps"]), backend_logs=0, switchyard_logs=0)
    gateway = defaultdict(list)
    for line in lines(directory, manifest, "switchyard-", "switchyard", coverage):
        # Switchyard's request summary includes status. Ignore free-form error details.
        summary = line.partition(" error=")[0]
        attempt, status = CORRELATION.search(summary), STATUS.search(summary)
        if attempt and status:
            served = SERVED.search(summary)
            gateway[attempt[1]].append((int(status[1]), served[1] if served else None))

    runs = defaultdict(list)
    previews, responses = [], defaultdict(list)
    attempts = Counter()
    for line in lines(directory, manifest, "daedalus-backend-", "backend", coverage):
        try:
            row = json.loads(line)
        except ValueError:
            coverage["undecoded_lines"] += 1
            continue
        fields = row.get("fields") if isinstance(row, dict) else None
        if not isinstance(fields, dict) or "event" not in fields:
            coverage["non_event_lines"] += 1
            continue
        event, attempt = fields["event"], fields.get("correlation_id")
        if event == "model_forward_started":
            if isinstance(attempt, str):
                attempts[attempt] += 1
            if fields.get("origin") == "autonomy_plan":
                previews.append(attempt if isinstance(attempt, str) else None)
        elif event in ("model_forward_responded", "model_forward_failed") and isinstance(attempt, str):
            status = fields.get("http_status")
            if event == "model_forward_failed":
                responses[attempt].append("failed")
            elif type(status) is int and 100 <= status <= 599:
                responses[attempt].append(f"http_{status}")
            else:
                responses[attempt].append("unknown")
        span = row.get("span")
        run_id = (span.get("run_id") if isinstance(span, dict) else None) or fields.get("run_id")
        if not isinstance(run_id, str) or not run_id:
            coverage["unscoped_events"] += 1
            continue
        if event in MODEL_ATTEMPTS:
            attempt = fields.get("correlation_id")
            if isinstance(attempt, str):
                attempts[attempt] += 1
        runs[run_id].append(fields)

    outcomes, failures, signals, joins = Counter(), Counter(), Counter(), Counter()
    latencies = defaultdict(list)
    targets = Counter()
    paired = {}
    for run_id, events in runs.items():
        starts = [f for f in events if f["event"] == "run_started"]
        ends = [f for f in events if f["event"] == "run_finished"]
        if len(starts) != 1 or len(ends) != 1:
            coverage["ambiguous_runs" if max(len(starts), len(ends)) > 1 else "partial_runs"] += 1
            continue
        end = ends[0]
        outcome = end.get("outcome")
        if outcome not in OUTCOMES:
            outcome = "unknown"
        outcomes[outcome] += 1
        paired[run_id] = outcome
        ms = end.get("elapsed_ms")
        if type(ms) is int and ms >= 0:
            latencies[outcome].append(ms)

        for f in events:
            event = f["event"]
            if event in SIGNALS:
                signals[event] += 1
            if event == "briefing_text_fallback":
                shape = f.get("call_shape")
                if shape in ("missing", "wrong_tool", "multiple"):
                    signals[f"briefing_renderer_{shape}"] += 1
            if (
                event == "tool_call_finished"
                and f.get("is_error")
                and not f.get("approval_required")
            ):
                signals["tool_error_receipts"] += 1
            if event == "run_failed":
                kind = f.get("error_kind")
                failures[kind if kind in FAILURES else "other"] += 1
                status = f.get("http_status")
                if type(status) is int and 100 <= status <= 599:
                    failures[f"http_{status}"] += 1
            if event in MODEL_ATTEMPTS:
                status, served = gateway_result(f.get("correlation_id"), gateway, attempts)
                joins[status] += 1
                if served:
                    targets[served] += 1
                if status.startswith("http_2") and outcome == "failed":
                    joins["2xx_attempts_in_failed_runs"] += 1

    commits, worker_pairs = worker_summary(directory, manifest, coverage, paired)
    report = {
        "coverage": coverage,
        "paired_runs": sum(outcomes.values()),
        "outcomes": outcomes,
        "elapsed_ms": {
            key: {"samples": len(values), "median": median(values), "max": max(values)}
            for key, values in latencies.items()
        },
        "run_failure_signals": failures,
        "events_in_paired_runs": signals,
        "gateway_attempts": joins,
        "gateway_2xx_targets": targets,
    }
    if previews:
        report["automation_previews"] = preview_summary(previews, responses, gateway, attempts)
    if commits:
        report["worker_commits"] = commits
        report["worker_backend_pairs"] = worker_pairs
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="capture directory containing manifest.json")
    args = parser.parse_args()
    try:
        report = summarize(args.directory)
    except (OSError, ValueError, KeyError, TypeError):
        parser.error("cannot read the capture or its manifest")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["paired_runs"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
