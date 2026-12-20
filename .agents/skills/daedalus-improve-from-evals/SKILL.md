---
name: daedalus-improve-from-evals
description: Run saved or supplied Daedalus question/answer evaluations, fix misses and verify deployed changes.
---

# Improve Daedalus from evals

A bare invocation runs the full saved suite now. Reuse its split, controls
and repetitions. Check the latest release separately. Investigate misses
and retain verified general fixes. Explicit inputs, selections, budgets
and verification-only requests take precedence. Test rows never authorize
real actions, publication or deployment.

## Prepare

From the parent root [freeze inputs](scripts/prepare_run.py) offline.
Default to `daedalus-agent-eval.csv`, falling back to the latest ledger-linked
snapshot. Accept a CSV path or `-` for pasted pairs. Use a CSV writer for
`question,output` with embedded quotes, commas or newlines. Keep supplied
actual responses separate from references.

```bash
skill=.agents/skills/daedalus-improve-from-evals
PRIVATE_RUN_DIR=$(python3 "$skill/scripts/prepare_run.py") || exit 1
FROZEN_CSV="$PRIVATE_RUN_DIR/inputs/frozen.csv"
EXPECTED_SHA256=$(jq -er .sha256 "$PRIVATE_RUN_DIR/discovery.json") || exit 1
runner="$skill/scripts/run_pairs.py"
python3 "$runner" inspect "$FROZEN_CSV"
```

Follow [saved-run instructions](references/saved-run.md) for report selection,
account checks, disposable connectors and deployment evidence. Recover setup
before asking for missing inputs. Record dataset digest, cases, settings,
revisions, build identities and rubric privately. Never expose answers or
grading rules in requests, prompts, retrieval, memory or fixes.

Before grading freeze facts, format, citation requirements, permitted tool scope
and required evidence. Separate scenarios from real actions. Split by underlying
fact or behavior, reserving passing controls. With one pair, vary a fact,
user or input in a second fixture and disclose the coverage limit.

## Reproduce through the Agent

Verify the [frontend origin and account](../../../submodules/daedalus-agent/docs/compatibility-api.md)
before sending a key to the app's `/v1`. Switchyard accepts the same alias.
Keep real account-specific questions on the intended account. Use disposable
services with working reads for hypothetical private lookups and all actions.
Bound cases, iterations and calls. Run serially, one reviewed live case at
a time. Use `all` only for a wholly suitable target.

```bash
python3 "$runner" run "$FROZEN_CSV" --expect-sha256 "$EXPECTED_SHA256" \
  --cases "$REVIEWED_CASES" --app-url "$DAEDALUS_APP_URL" \
  --api-key-file "$DAEDALUS_KEY_FILE" --results "$PRIVATE_RUN_DIR/baseline.jsonl"
```

[The runner](scripts/run_pairs.py) sends independent questions starting at row 1
without history or caller instructions. Account memory may still apply. Use
the real client or matched fixture for history, source policy or model choices.
Check `X-Daedalus-Run-ID`, completion and tool receipts before continuing.
Stop live cases on out-of-scope access. Preserve run ID and tool name.

## Compare and decide

1. Collect baseline before editing. Trace the first divergence by run ID.
   Correct runner, target, evidence or grading errors and rebaseline first.
2. Inspect both ends of each implicated contract. Agent owns scope, tools
   and delivery. Switchyard owns routing and continuation, Dynamo local
   serving, Context retrieval, Hindsight identity-bound memory and Sandbox
   execution. Test the smallest general fix at the boundary and through a
   candidate app reaching the changed build. For offline tests record fixture
   identity and limit conclusions accordingly.
3. Apply the [grader](references/grader-prompt.md) to completed runs under
   matched conditions. Save a reason per verdict. Exclude runner failures from
   answer grades. Repeat borderline pairs. Replace holdouts used to guide edits.
4. Retain attributable gains with passing controls as the next baseline.
   Undo only rejected edits. Stop on success, exhausted evidence or budget,
   or a genuine blocker.

Report graded denominators, improvements, regressions, untested rows, errors
and missing evidence. Compare latency, rounds and usage where relevant.
Keep fresh results per pass. Link frozen inputs, rubric, cases, repeats,
replay commands, verdicts, changes and rollout state from the private report.
Record it in `.artifacts/daedalus-co-design/ledger.md`.

## Verify a deployed change

Recover the named or matching report by digest and change. Keep supplements
separate. Recheck scope, origin, account and serving build including effective
config. Attribute mixed releases separately. Replay the saved settings,
rubric, assignments, controls and repetitions in fresh directories. Recreate
disposable peers with the deployed build. Move unsafe cases off live accounts
and document changed conditions. Compare like environments only. Link both
reports. For authorized rollouts record rollback triggers and prior release
beforehand, verify immediately and roll back failed releases when authorized.
Check recovery through the caller.
