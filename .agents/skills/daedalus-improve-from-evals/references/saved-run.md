# Run the saved suite

## Select the evidence

Read `discovery.json` from the preparation step. Paths in it are relative to
`.artifacts/daedalus-co-design/`. Use its `sha256` as `EXPECTED_SHA256`.
The helper compares the complete CSV bytes, including record order. Take the
latest matching grades and follow earlier reports for the original manifest,
split, rubric, supplemental inputs, connector fixtures and repetition counts.
Follow the matching report's replay instructions. If it provides a local
staging helper, inspect it and run it against the fresh `PRIVATE_RUN_DIR`.
Verify the copied protocol and recheck any pinned release before sending
traffic. Grade new answers from their own receipts.
When the current CSV has changed, establish fresh assignments and a new baseline.
Keep separate cases keyed by dataset digest, row number, environment and repetition.

`daedalus-agent-eval-results.csv` is an optional judge export. Its `output`
contains actual responses. Compare `input.question` and `reference_output.output`
to the local pairs before using it. A match establishes question order only.
Check the user, request path and run receipts before relying on any verdict.

Check the latest release against `.artifacts/daedalus-co-design/ledger.md`
and the serving workload. Before cluster reads export the Context checkout's
`.env` and set an independently approved literal `EXPECTED_CONTEXT`. Verify
the active context. Pin `--context`, namespace, container and timeout. In
`daedalus` match the serving image digest and effective configuration to
the changed release. Correlate run IDs with bounded logs (time, lines and
bytes). Summarize allowed fields locally without printing raw logs, payloads
or secrets. Record inaccessible paths and mixed versions as gaps.
Recover the changed behavior and release checks from the relevant entry. For
example, a scripted tool repair can prove the runtime delivered a correction.
Measure how often the serving model repairs the call separately.

## Select the application and account

Use the explicit application URL and key path when supplied. Otherwise recover
the last verified frontend origin from the matching run or release check. On
this installation the Agent's local Google callback origin is a useful
cross-check. Require an independent UI or deployment match before sending
credentials. Verify TLS, the UI page and unauthenticated denial on
`/v1/models`. Use the app base ending in `/v1` as `DAEDALUS_APP_URL`.
The model gateway accepts the same alias and lacks the Agent's tool loop.

Unless the user supplied a different file, set
`DAEDALUS_KEY_FILE="$HOME/.config/daedalus/probe-api-key"`.
Verify the authenticated model list and the
one key's owner against the intended account. Use the
[frontend's key contract](../../../../submodules/daedalus-agent/frontend/server/apiKeys.ts)
and a scoped read of that key's record when needed. Compare in memory and
record only the outcome. Keep keys, identity values, raw events and origins
out of terminal output and tracked files. Honor the Context environment and
literal context guard for every cluster read.

## Run the two selections

1. Recover the saved split from `inputs/manifest.json` and the most recent
   selections, supplements and repeats from `inputs/plan.json` in the
   matching directory. Older runs may keep their manifest at the top level.
   Check each file against its recorded digest. If no matching run exists,
   create the rubric, split and assignments from the new pairs.
   Recheck scope for every row. The historical dispatch lists include
   hypothetical questions that triggered real private reads. Move these and
   action cases to disposable peers. Preserve account-bound facts on the
   verified account when the question calls for them. Record any change of
   assignment before submitting questions.
2. For the isolated selection, inspect the previous fixture entrypoint.
   Rebuild it with the current frontend, stream worker, backend and Redis
   digests and effective workflow. Use a private network, fresh account and
   credentials, synthetic memory and working read peers. Limit outbound
   requests to the verified model route. Check peer reads, the tool catalog
   seen by the model and the actual backend build. Remove only this run's
   disposable resources when done.
   Check dated fixtures against the application's clock and time zone. If a
   saved event has already passed, mark affected answers for review. Freeze
   a future event for a separate matched comparison and verify any weekday
   the answer gives. Keep the original results.
3. Start with one attempt per row and the saved control and target repetitions.
   Keep application requests serial. Use the runner's 180-second deadline
   unless the original experiment specifies another. Check the returned run
   ID, terminal event and tool results before sending the next live question.
   Stop live traffic on an out-of-scope read. A timeout may leave work on the
   server. Trace it before deciding whether to retry. Keep failed attempts.
4. Apply the saved rubric, compare matched runs and continue with bounded
   experiments on the earliest confirmed failure. Record the next reproducible
   run under the private directory. Keep `inputs/frozen.csv` beside the
   frozen conditions and link the report from the ledger so the next invocation
   can find it.
