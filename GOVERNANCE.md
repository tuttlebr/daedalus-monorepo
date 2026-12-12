# How Daedalus is maintained

I'm [Brandon Tuttle](https://github.com/tuttlebr). I build Daedalus for personal
use and to learn how self-hosted assistants work. No company directs this
project. Names of upstream projects, hardware and model providers describe
what the software uses. They imply no affiliation or endorsement.

I want someone to be able to start with a working chat session, inspect how a
request travels through the system and add services as needed. Keeping that
path understandable and maintainable by one person guides what I merge.

## Priorities and decisions

I handle security reports privately. In the issue queue, I prioritize data
loss, access barriers and regressions in working setups. I welcome fixes that
simplify setup and make failures easier to reproduce. A new integration needs
a use case, a test strategy and a plan for its maintenance.

Use the [component map](README.md) to find where a decision belongs. Discuss
changes that affect several components in the
[stack tracker](https://github.com/tuttlebr/daedalus-monorepo/issues) and link
the component pull requests. Keep the reasoning, alternatives and compatibility
impact in the discussion. I make the final decisions about scope, merges,
releases and access. You can ask me to reconsider by adding evidence or a
smaller proposal to the original discussion.

## Getting involved

Reproducing a bug, checking instructions on another platform or explaining a
workaround helps. You can review a pull request without write access.
[Contributing](CONTRIBUTING.md) covers the workflow. The
[code of conduct](CODE_OF_CONDUCT.md) applies to me as well.

I maintain the project in my spare time. Issues record requests and decisions.
They carry no delivery dates. If I pause work on a component, I'll describe
the support status in its README. Before someone takes on maintenance duties,
agree on the scope, access and handoff in the repository. Never share account
credentials.

See [Maintaining Daedalus](docs/maintaining.md) for triage, security and release
procedures.
