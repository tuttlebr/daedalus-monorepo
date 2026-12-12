# Contributing to the Daedalus stack

I welcome documentation fixes, bug reports and focused patches.
Use this repository for integration guides, stack-wide maintenance scripts
and the submodule commits pinned in the Git tree. For a component
change, work in that component's repository. The [service map](README.md)
identifies each owner. A useful first contribution is to try the public setup
in a clean checkout and clarify a missing prerequisite.

Search [open and closed issues](https://github.com/tuttlebr/daedalus-monorepo/issues?q=is%3Aissue) before
starting. For a new dependency, large feature or incompatible change, describe
the use case in an issue first. Small fixes can go straight to a pull request.

## Check a change locally

Follow [Start developing](README.md#start-developing) first. The offline
suites use the public Agent, Context and Switchyard checkouts at their pinned
revisions. They use Python 3.12 and synthetic inputs.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m unittest discover -s .agents/skills/daedalus-co-design/scripts
python -m unittest discover -s .agents/skills/daedalus-improve-from-evals/scripts
```

Both runs should finish with `OK`. A gateway test skips without a built
binary. You don't need credentials, a private evaluation export or a running
cluster. For a documentation change, check the links and run any local examples
you changed. Use the [integration checks](docs/service-integration.md#develop-and-check-a-change)
when a change affects more than one service.

## Changes across repositories

Open a pull request in each affected component and link the related changes.
Explain what existing clients will see during a mixed-version rollout. Include
a rollback path for configuration changes. Keep service addresses, ports,
authentication and stored data compatible. A breaking change needs the owner's
explicit agreement.

Commit in each component separately. Update a parent pin only for an intended,
available component commit. Inspect `git diff --submodule=log` before proposing
the parent change. Avoid sweeping in other local checkouts. Keep private
evaluation exports and deployment observations out of examples.

See [governance](GOVERNANCE.md) for project priorities and how I make decisions.

## Keeping local branches current

Use the [checkout instructions](README.md#start-developing) for a build at
the recorded commits. Git normally checks out submodule commits with a
detached HEAD. For development, switch each component you want to follow to
its local `main` branch and verify that it tracks `origin/main`. For example,
run `git -C submodules/daedalus-agent switch main` in a clean checkout. A
branch may already be newer than the parent's pin.

For a clone using Git's default hooks directory and checkout behavior, review
[the synchronization script](scripts/sync-main.sh) and run these commands
from the parent root. They affect this clone only.

```bash
git config --local fetch.recurseSubmodules true
hook=$(git rev-parse --git-path hooks/post-merge)
cp -n scripts/sync-main.sh "$hook"
git pull --ff-only
git submodule status
```

A fetch updates remote references for initialized components without
changing files. After a pull advances the parent by merging or fast-forwarding
`main`, the hook fast-forwards clean component branches to the recorded
commits. Leave `submodule.recurse` unset and use the plain pull above.
Git's recursive checkout can detach HEAD. A rebase or an already up-to-date pull does not run
the hook. Run `scripts/sync-main.sh` to check the pins again.

To try newer component commits before the parent adopts them, run
`scripts/sync-main.sh --latest`. This fetches and fast-forwards to each
`origin/main` without staging any pins. A leading `+` in `git submodule status`
means the component differs from its pin. Both modes skip local changes,
detached checkouts, other branches and non-fast-forward updates.

The install command preserves an existing hook. If you use one, integrate
the script into it explicitly. The installed copy stays fixed until you
review and replace it. To undo this setup, remove only the copy you installed
and restore the previous local value of `fetch.recurseSubmodules`.

## Working together

Follow the [code of conduct](CODE_OF_CONDUCT.md). [Get help](SUPPORT.md) or
[report a vulnerability privately](SECURITY.md#report-a-vulnerability).
I'm [Brandon Tuttle](https://github.com/tuttlebr), the maintainer. I make the
final call on scope, merges and releases. I review changes as time allows.
Explain tradeoffs on the issue or pull request so others can follow the
decision. If I decline a change, you're welcome to bring new evidence or a
smaller proposal.

Fork the repository or use a branch you can push to. Start from `main`,
follow the surrounding style and add a regression test for changed behavior.
Keep the diff focused. Update examples with the code and check
[accessibility](SUPPORT.md#accessibility) where relevant. Submit only work you
have the right to contribute under [Apache 2.0](LICENSE). Identify third-party
sources, versions and licenses, preserve notices and mark your modifications.

## Pull requests

Open a pull request against `main`. Link the issue, explain what a user will
notice and list the checks you ran, their results and any gaps. Call out
new dependencies, configuration and recovery steps. Check `git diff --check`
and review staged files for private data. Use synthetic examples. A source
change never requires access to the maintainer's deployment.
