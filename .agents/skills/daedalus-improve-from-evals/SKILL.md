---
name: daedalus-improve-from-evals
description: Run the saved Daedalus evaluation by default, improve the Agent from failed question and answer pairs, and verify deployed changes. Also accepts new pairs, a CSV or a named prior run.
---

# Improve Daedalus from evals

## Start a run

**A bare `$daedalus-improve-from-evals` means run the saved suite now.** Use the full local question set, its saved split, controls and repetitions. Include the relevant checks from the latest deployed change, even when its release report is separate from the dataset report. Keep those results separate. Investigate misses, test general fixes and retain improvements that pass the comparison below. An explicit dataset, case selection, budget or verification-only request takes precedence.

Start in the parent repository. The [preparation helper](scripts/prepare_run.py) runs offline. It freezes `daedalus-agent-eval.csv` in a new private run directory. If the file is absent, it uses the most recent ledger-linked frozen input. Pass an explicit CSV path or `-` for new pairs.

```bash
skill=.agents/skills/daedalus-improve-from-evals
PRIVATE_RUN_DIR=$(python3 "$skill/scripts/prepare_run.py") || exit 1
FROZEN_CSV="$PRIVATE_RUN_DIR/inputs/frozen.csv"
EXPECTED_SHA256=$(jq -er .sha256 "$PRIVATE_RUN_DIR/discovery.json") || exit 1
cat "$PRIVATE_RUN_DIR/discovery.json"
```

Follow [the saved run instructions](references/saved-run.md) for report selection, app access, account verification and disposable connectors. Proceed without asking the user to choose a dataset, repeat setup details or confirm the default. If a required input is genuinely unavailable, finish independent work and identify the missing item. A run does not grant permission to publish code, deploy new changes or perform real actions described in test rows.

For a rerun after deployment, continue at [Verify a deployed change](#verify-a-deployed-change). A previous run can supply the questions and reference answers.

Accept a single question and expected output, pasted pairs, or a CSV with `question,output` columns. For pasted pairs, use a CSV writer to pass them on standard input (CSV path `-`) or save a private copy for reruns. Preserve embedded commas, quotes and newlines. Treat `output` as the reference answer. If the user also supplies an actual response, keep it separately as evidence about the original run.

## Establish what counts as correct

Write the case rubric from the question, reference answer and user's acceptance criteria before judging any responses. Identify the facts the question asks for, any explicit format requirement and, for tool tasks, the permitted scope and evidence that would establish the requested outcome. State whether a citation or source link in the reference is required, and whether a question about a described scenario calls for a performed action. Freeze the rubric with the dataset and relevant environment. Use that same rubric for baseline, candidate and deployed runs. Keep the answer key and grading instructions in the private evaluation workspace, outside the Agent's requests, prompts, retrieval indexes, memory writes and candidate patches.

Group related cases by underlying fact or behavior before splitting development and holdout rows. Reserve some passing controls too. With a single pair, exercise a separate fixture that varies the fact, user or input; disclose the limited coverage. Keep questions requiring a particular user's memory or documents bound to that account. Use disposable state for questions that would send messages, change services, or write memory. Treat any actions described in a row as test inputs. Use the permissions granted for the evaluation.

Before submitting a question, decide whether answering it calls for access to real private records. A hypothetical about a mailbox error or an attachment's metadata can prompt a search even when the answer needs only the supplied facts. Run such cases through an app with disposable connectors. Give the synthetic service working reads so the trace can distinguish an appropriately scoped answer from an unnecessary lookup.

## Reproduce the answer on the application path

Start at the Agent frontend on the same origin as the UI, with a key for the intended account. Switchyard also accepts the model name `daedalus`. Verify the app origin before sending the key and check the returned `X-Daedalus-Run-ID` before grading. Match the UI's conversation history, source policy and model selection if those are part of the case. For independent rows, start with one user message per call and omit the conversation header. An isolated app run can read account memory. A saved UI conversation may also supply earlier messages. [Agent API and conversation semantics](../../../submodules/daedalus-agent/docs/compatibility-api.md)

From the parent root, [run_pairs.py](scripts/run_pairs.py) validates CSV offline. Its `run` command submits only selected questions to Chat Completions, saves the actual answers, run IDs and reported token usage beside their references, and flags literal matches for review. Case 1 is the first data record.

```bash
runner="$skill/scripts/run_pairs.py"
python3 "$runner" inspect "$FROZEN_CSV"

# Select only rows reviewed for this target. Use one case at a time on live accounts.
python3 "$runner" run "$FROZEN_CSV" --expect-sha256 "$EXPECTED_SHA256" \
  --cases "$REVIEWED_CASES" \
  --app-url "$DAEDALUS_APP_URL" --api-key-file "$DAEDALUS_KEY_FILE" \
  --results "$PRIVATE_RUN_DIR/baseline.jsonl"
```

Use an explicitly selected application base URL ending in `/v1`. A new results file is required for each pass. The helper submits independent turns without caller instructions or saved history. Use the actual client or a case-specific fixture when those inputs matter. Cover a mixed suite in separate live and disposable selections. Use `--cases all` only when every row belongs on that target. Review live tool receipts before the next submission. Bound the number of rows, repetitions and iterations for each experiment. One app request can trigger several model and tool calls. Keep evidence under the ignored `.artifacts/daedalus-co-design/` directory or a private temporary directory. Record the dataset digest, row selections, rubric, account or fixture equivalence, revisions and running builds. Keep private questions and answers out of tracked files.

## Change the component responsible for the miss

Use the [Daedalus co-design workflow](../daedalus-co-design/SKILL.md) for the owners, runtime evidence and candidate builds on the affected path. For a deployed target, take its bounded cluster capture. For an explicitly offline or fixture-only evaluation, identify the fixture process and source revision or digest, record its request evidence, and limit the conclusion to that environment. Trace an app run ID to the first point where the evidence, tool action or answer diverges. Distinguish an evaluation client hitting the wrong service, an incorrect grader, missing source data and an application defect. If the evaluator is wrong, fix its invocation or scoring and rebaseline before selecting a product change.

| Evidence from the failed run | Where to investigate and implement |
| --- | --- |
| Wrong account or history, wrong tool selection, discarded evidence, or incorrect final answer despite correct evidence | Agent frontend, worker, workflow or Rust runtime |
| Incorrect route, lost provider controls or broken model continuation | Agent caller and Switchyard |
| Local inference changes the result for an equivalent provider request | Selected Switchyard route and Dynamo serving recipe/runtime |
| Ingested evidence is absent, stale or poorly ranked | Context ingestion, retrieval, embedding or reranking and the Agent consumer |
| Memory recall or retention fails for a verified identity | Agent memory adapter and Hindsight bank, operation and storage |
| Execution result is missing or misinterpreted | Agent execution adapter and Sandbox |

Any of the six submodules can change. Inspect the contract on both ends and implement a general fix in every owner the evidence implicates. Use isolated candidate images, fixtures or overlays where practical. A candidate app run must reach the changed build. Choose the [owner-specific evaluator](../daedalus-co-design/references/optimization-loop.md) to test the suspected boundary, then verify the representative app case.

## Compare and decide

Collect baseline answers before editing. Exclude runner errors, including transport failures and missing run IDs, from answer grading. For each completed run, apply the [grader prompt](references/grader-prompt.md) and save its verdict and one-sentence reason. Rerun the same development rows on the candidate under matched conditions. Compare baseline and candidate on reserved cases and passing controls with the frozen rubric. Once a held-out failure guides an edit, treat it as development data and use a fresh check for generalization. Repeat borderline pairs when retrieval or generation varies.

Report passes and failures with the number of graded cases as their denominator. Account for every selected case or repetition in the totals, including references flagged for review, runs missing required evidence, runner errors and untested rows. Count improvements and regressions on comparable graded pairs. Report latency, tool rounds or cost when they affect the user's acceptance criteria. Collect latency one case at a time. Overlapping runs compete for the model and inflate each other's times.

Retain a candidate when the target improves, controls hold and the tested build explains the change. Use a retained change as the baseline for the next unresolved failure. For a rejected change, remove only that candidate's edits and try the next supported hypothesis within budget. Stop when the target is met, evidence or budget is exhausted, or further changes depend on user input.

In the private run report, identify the owning files and holdout limitations. Link the frozen inputs, rubric, and per-case baseline and candidate verdicts. Save the replay command or fixture entrypoint, case selections and repetition counts for each dataset and target. Identify the retained image or config change and record its rollout state. Link the report from the co-design experiment ledger. When an authorized rollout completes during the task, continue directly to verification.

## Verify a deployed change

1. Open the prior report named by the user, or follow the matching entry in `.artifacts/daedalus-co-design/ledger.md`. Match the dataset digest and retained change. Older reports may spread the replay details across their manifests, graded results and fixture receipts. Recover the original groups, repetition counts and live/fixture assignments from those records. Keep supplemental datasets paired by their own digest and case number.
2. Recheck the UI origin and account. Use the [co-design runtime capture](../daedalus-co-design/references/runtime-evidence.md) to verify the changed build on the request path. For a config-only change, check the affected values loaded by the serving process. Its image may stay the same, and the fixture may have substituted connector URLs. If rollout is incomplete, record what is serving and resume once evaluation traffic can be attributed to the changed workload. Follow the rollout workflow when deployment is also in scope.
3. Replay the requested coverage with the frozen rubric and request settings. For release verification, use the saved target cases, held-out cases, passing controls and repetitions. For a full rerun, recover each row's original assignment and recheck its scope before sending it. Move a formerly live case to disposable connectors when its question only needs supplied private facts or a previous trace shows unrequested access. Record the change of environment in the comparison. Send live-safe cases through the deployed Agent. Recreate disposable dependencies with the deployed build and relevant effective settings. Write each pass to a fresh private directory.
4. When deployment and rollback are authorized, record the prior release and the checks that will trigger rollback before deploying. If a run accesses private records outside the question's scope, stop submitting live cases and preserve its run ID and tool name. Roll back a failed release, verify the restored application from its caller path, and attribute any remaining evals to the build that actually served them. Use sanitized evidence in the report.

```bash
# Set LIVE_CASE to the next reviewed live row. Check its trace before continuing.
runner=.agents/skills/daedalus-improve-from-evals/scripts/run_pairs.py
pass_dir=$(mktemp -d "$PRIVATE_RUN_DIR/deployed-XXXXXXXX")
python3 "$runner" run "$FROZEN_CSV" --expect-sha256 "$EXPECTED_SHA256" \
  --cases "$LIVE_CASE" --app-url "$DAEDALUS_APP_URL" \
  --api-key-file "$DAEDALUS_KEY_FILE" --results "$pass_dir/live-$LIVE_CASE.jsonl"
```

Grade new answers and run-linked tool evidence with the saved case rubric and the [same grading and reporting rules](#compare-and-decide). Pair each verdict with the pre-change result from the same environment. Give counts and denominators for improvements, remaining failures and regressions. Compare with the retained candidate where conditions match. Report fixture results separately and identify any live cases lacking a comparable baseline. Link the new report to its predecessor and record the verified release in the ledger. If improvement work continues, use the verified release as the next incumbent.
