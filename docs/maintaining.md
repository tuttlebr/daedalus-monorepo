# Maintaining Daedalus

[Project decisions](../GOVERNANCE.md) · [Contribution workflow](../CONTRIBUTING.md) ·
[Private reporting](../SECURITY.md)

## Review the queue

- Check private reports before public issues. If someone posted sensitive
  information, limit further exposure, arrange revocation and move the report
  to the private channel. Follow the [conduct policy](../CODE_OF_CONDUCT.md)
  for abuse.
- Thank the reporter. Reproduce bugs with synthetic input and ask for the
  smallest missing detail. Link duplicates to the original. Keep the public
  explanation free of private data, including details from private repositories.
- Use `bug`, `question`, `documentation`, `enhancement` and `accessibility` to
  identify work. For accessibility reports, prioritize blocked tasks, share
  workarounds and invite the reporter to check the fix.
- Use `good first issue` when you can name the file, expected result and a
  local check. Use `help wanted` when a contribution would be useful. Avoid
  putting tasks that need private systems in the beginner queue.
- Review behavior, test coverage and maintenance cost. Explain why you decline
  a proposal and what could change the decision. Credit contributors, including
  people who reported, tested or documented a fix. Ask before naming someone
  from a private report.

When deciding where to spend time, compare unanswered questions, the age of
the oldest pull requests awaiting review and recurring setup problems since
the last release. Use [GitHub's issue filters](https://github.com/tuttlebr/daedalus-monorepo/issues?q=is%3Aissue+is%3Aopen+comments%3A0)
and the same filters in the owning repository. If the same question keeps
coming up, fix the example. If reviews pile up, narrow the work in progress
and set expectations in the tracker. These checks need no application telemetry.

## Repository settings

Check each repository separately when setting it up or changing visibility.

1. Protect accounts with multifactor authentication and keep recovery codes
   offline. Review collaborators and app access. Grant only the permissions
   each task needs.
2. Verify Issues, the labels above, private reporting on public repositories
   and the links in the issue chooser. Use the public parent for private
   reports about components without a reporting button. Check that the
   maintainer receives advisory notifications.
3. Review branch rules for `main`. Block deletion and force pushes where
   available. Require checks only after confirming they run on the relevant
   events. Keep a path for a solo maintainer to merge reviewed work without
   requiring a second account.
4. Review Dependabot alerts, security updates, code scanning, secret scanning
   and push protection where available. Keep workflow permissions narrow.
   Never supply production credentials or a self-hosted deployment runner to
   untrusted pull requests. Pin third-party actions to reviewed commits.
5. Review dependency pull requests against upstream release notes, lockfiles,
   licenses and image pins. Test changes with the affected consumers. Keep
   coordinated image, chart and provider changes together. Review submodule
   revisions explicitly.

## Security response

The maintainer owns triage. Record the affected revisions, who can trigger
the issue, what data or privileges are at risk, evidence of active misuse
and which other components consume the affected interface. Keep evidence in
the private report. Revoke compromised tokens immediately. Review access logs,
contain the problem and give affected operators mitigation steps.

Reproduce in an isolated environment. Coordinate privately with upstream
projects and affected component owners. Test the fix and rollback with
synthetic data, then coordinate the release and advisory. Include vulnerable
and fixed revisions, any required rotation or data recovery steps and how to
verify the fix. Check that parent pins pick up the corrected revisions.

## Before a release

- Check the source, reachable history, tags, large files and proposed artifacts
  for credentials, private examples and site-specific information. In each
  repository run `gitleaks git --redact --log-opts=--all` with Gitleaks 8.30.1
  or a compatible version. Review matches privately. Deleting a line leaves
  earlier commits intact. Coordinate any history rewrite separately.
- Verify rights to distribute the exact contents. Keep upstream attribution,
  licenses and notices. Check patches, downloaded weights, specifications,
  datasets and chart archives individually. In particular, review
  [Context's publication checklist](https://github.com/tuttlebr/daedalus-context/blob/main/docs/publication.md).
  Exclude material without established permissions. Check the project name
  and branding for conflicts before distributing a new package.
- Run the owning repository's checks from a clean checkout. Try the documented
  setup as a new user. Check keyboard navigation, zoom, screen reader output
  and plain text alternatives for affected flows. Include captions and a text
  transcript for demonstrations.
- For images, scan dependencies and generate a software bill of materials.
  Record immutable digests, build provenance and verification instructions
  with the release. Separate source releases, image publication and deployment.
- Publish the component commits before advancing parent pins. Test the public
  checkout without private credentials. Verify each intended private checkout
  separately. A submodule pin does not grant access to the repository.
- Use the component's existing versioning convention. Summarize changes,
  compatibility, upgrade order, rollback, verification limits and contributors
  in the release notes. Link to an example and the correct support channel.
  Share the release in relevant communities only with permission.

A release does not authorize any change to a running installation.
