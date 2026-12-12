# Security policy for the Daedalus stack

## Report a vulnerability

Use [Report a vulnerability](https://github.com/tuttlebr/daedalus-monorepo/security/advisories/new)
under this repository's Security tab.
Keep details out of public issues, pull requests and workflow logs.
If the form is unavailable, ask for private reporting to be enabled
in the [stack tracker](https://github.com/tuttlebr/daedalus-monorepo/issues).
Post only that request and wait for a private channel.

Include the affected commit or image, prerequisites, a minimal reproduction
using synthetic data, the expected boundary and the impact you observed.
Test only on systems you control or have permission to use. Remove credentials,
private addresses and user data. Revoke exposed credentials immediately.

## Support and disclosure

I review reports against `main` as time permits. Include older revisions if
they help identify a regression. There is no guaranteed response time or
backport schedule. I assess who can trigger the issue and what they can
access, then coordinate a fix or mitigation privately with affected maintainers.
Please coordinate disclosure in the report. For confirmed vulnerabilities,
I use GitHub advisories to explain affected versions, workarounds and how to
update. Say whether you want public credit.

## Scope

Report unsafe interactions between services, errors in the pinned checkout or
exposure of private data by the evaluation and maintenance scripts. For a
problem confined to one public component, use that repository's Security tab.
Use this form for Sandbox, Hindsight and reports that span repositories.
