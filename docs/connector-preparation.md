# Prepare a connector review

Use the pinned Agent checkout and Python 3.12 with the dependencies in
[`connectors/requirements.txt`](../submodules/daedalus-agent/connectors/requirements.txt)
installed. The command runs offline. It creates a new unsigned candidate with
all 44 decisions blocked. It cannot enroll a service, sign or deploy.

## Assemble the inputs

Use a directory outside the repository, owned by your account with mode
`0700`. Supply four regular files. Keep credentials and private keys out of
all four. The tool rejects common credential fields and token formats, but
an opaque secret can look like an ordinary identifier.

| File | What to supply |
| --- | --- |
| `bindings.json` | A nonempty array of reviewed [Agent bindings](../submodules/daedalus-agent/docs/connector-permissions.md#prepare-a-candidate-release). Each owner, operation and resource combination must be unique. Use the exact adapter scope, peer, account and credential version identifier. |
| `boundary.json` | The reviewed JSON object describing the intended service peers and access controls. Include egress rules and provider permissions for the listed bindings. |
| `builds.json` | Lowercase SHA-256 hex digests for `runtime`, `worker`, `frontend`, `scheduler`, `authority_image` and `egress`. Hash the exact bytes of `boundary.json` for `egress`, including any final newline. |
| `authority.ref` | The registry and repository followed by `@sha256:` and the same digest used for `authority_image`. |

## Generate and inspect

For the public monorepo use
[`make prepare-github`](service-integration.md#deploy-the-connectors) to
derive the inputs and evidence automatically. The root deployment command
supports one operation per Helm release, either a K1 backend status read
or a G1 public commit read. Other profiles can be prepared and tested
offline. They have no deployment target in this command.

From the monorepo root, set `inputs` to that private directory. Stop if
preparation fails.

```bash
candidate=$(python3 -I -B scripts/connector_prepare.py --inputs "$inputs") || exit 1
printf '%s\n' "$candidate"
```

The path points to a new `connector-owner-*` directory under
`${XDG_STATE_HOME:-$HOME/.local/state}/daedalus-co-design`. Use
`--output-root DIRECTORY` to select another parent. The command copies
only the four inputs and adds the exact design, generated inventory,
blocked review and `tests.md`.

Inspect `tests.md` alongside the [approval matrix](service-connections.md#draft-approval-matrix).
The report records simulated requests from one representative operation per
row in each mode. Check the actual bindings, provider credentials' permitted
actions, image digest and egress controls separately. The offline checks
cannot establish live access or prove that a network policy is enforced.

When ready, run `./scripts/review-connectors.sh "$candidate"` to review each
connector. Use `./scripts/review-connectors.sh --resume "$candidate"` to
continue saved progress. If the inputs, design or Agent source change,
generate a fresh candidate. Keep service activation gated on the completed
audit and a verified owner signature.

## Additional source adapters

The [receiver](../scripts/connector_receiver.py) matches a hashed, expiring
bearer to the signed owner, account, resource, operation and credential
version. Each receiver has its own TLS identity and registry. Keep the
provider credential on that receiver. The Sandbox and knowledge adapters
use fixed internal HTTP upstreams and need separate access rules before use.

| Adapter | Required provider access |
| --- | --- |
| [Sandbox capabilities](../scripts/connector_sandbox.py) | A v1 service credential and a fixed private service address. The receiver exposes only the capabilities request. |
| [Context curated search](../scripts/connector_knowledge.py) | A separate Milvus search account for the named collection, plus the embedding and reranking endpoints. |
| [Hindsight recall](../scripts/connector_knowledge.py) | A provider credential scoped to the service tenant. The receiver checks for the owner's existing bank before recall. |
| [GitHub App issuer](../scripts/connector_github.py) | A dedicated installation and repository ID, with contents read access. This separate issuer is for a direct private repository adapter. The pinned Agent transport still needs GitHub's required User-Agent header before that path can be activated. |
