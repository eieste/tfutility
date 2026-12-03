# Maintenance review

## Decisions for this update

- Target Python 3.13 and 3.14; run the full test suite and package build on both in CI.
- `forcedremotesource` allows remote source types other than registries without requiring a registry version. Registry addresses still require `version`.
- Keep automatic releases, but only on successful validation of the current main revision and when semantic-release creates a new release. Publishers check out its tag.
- Stabilize existing commands and add non-writing source-swap modes before a larger redesign.

## Findings and work completed

| Priority | Finding | Change |
| --- | --- | --- |
| High | Source swaps used stale line positions, could modify the wrong attribute, and truncated files directly. | Use HCL syntax positions, validate all proposed changes before writing, replace files atomically, preserve unchanged files and comments. |
| High | Release jobs could run after failed validation, without a new release, or against the wrong revision. The Docker workflow read a nonexistent VERSION file. | Gate release and publishing, use the returned release tag, derive the image tag from that release. |
| High | Parser produced incorrect block identifiers, missed consecutive decorators, and could access lines before the beginning of a file. | Extract real block labels, fix decorator scanning, add regression tests. |
| Medium | Invalid dates, absent sources and input errors could raise unhandled exceptions; missing commands could return success. | Handle invalid input and policy violations with documented exit codes. |
| Medium | File discovery accepted arbitrary explicit files and duplicated overlapping paths. | Restrict to Terraform files and deduplicate. |
| Medium | Package discovery, Python requirements, build targets and coverage configuration were inconsistent. | Explicit package discovery, Python metadata, modern build targets, CI matrix and wheel smoke test. |
| Medium | Examples and pre-commit hook identifiers were inconsistent with CLI implementation. | Correct examples and hooks, document preview and check modes. |

## Verification

Original baseline: 25 passed, 2 failed under Python 3.13.5. After the update: 45 passed, 86% branch-inclusive coverage; Ruff checks and formatting passed. Sphinx built with `-W`. Wheel and source distribution built offline; the wheel was installed into a separate environment and CLI help and version verified.

Docker image builds, pre-commit hook execution and GitHub release/publishing jobs still need live validation. No release was published. See the dependency update below for Python 3.14 and advisory verification.

## Remaining maintenance work

- Keep the HCL parser on the tested 8.2 minor series and extend the syntax corpus before upgrading to a new minor or major version. Review lockfile updates and run the complete test matrix.
- Verify the standalone PyPI publishing workflow and the existing Trusted Publisher configuration in a live run. Update semantic-release and action versions after checking compatibility.
- Resolve the existing flatdev documentation/configuration discrepancy: the README describes a required `FLATDEV_IMAGE` environment variable, while the current Compose file specifies an image directly. The existing local Dev Container changes were not modified.
- File replacement is atomic per file, not across a set of files. Preserve permissions but do not claim preservation of all filesystem metadata. Consider a rollback strategy and further symlink/permission tests if needed.
- Remote-source checks are static heuristics, not full validation of module addresses or a guarantee of version pinning. Define supported address forms and test them explicitly.

## Feature roadmap

1. JSON and SARIF diagnostics with stable rule IDs, file and line information for integration with CI and editors.
2. Project configuration for exclusions, date policies and module source rules, with a single command to run all checks.
3. Separate source pinning rule for Git refs and registry version constraints, plus an optional policy for allowed registry hosts.
4. An inventory and expiry report for modules, import and moved blocks; never automatically remove infrastructure migration blocks based on age alone.
5. Support for additional Terraform/OpenTofu block types and syntax, with an explicit compatibility matrix and fixture-based tests.

## Dependency update (2026-12-02)

- Migrated python-hcl2 from 4.3.5 to 8.2.0, using its public parse-tree and serialization APIs. The new adapter restores block locations from syntax nodes because the new serialization API did not emit them in the tested cases. The compatibility corpus exercises nested blocks, expressions, heredocs, comments, and inline module blocks.
- Updated argcomplete, pytest, pytest-cov, pytest-mock, coverage, pre-commit and Sphinx packages. The `uv.lock` file records direct and transitive dependencies. The published package keeps compatibility ranges, while development and CI use locked versions.
- `make audit` uses uv's OSV advisory integration. On 2026-12-02 it reported no known vulnerabilities or adverse project statuses in 81 dependency packages for each supported Python version. This is a point-in-time advisory check, not a security guarantee.
- Verified 49 tests on Python 3.13.5 and 3.14.10; 87% branch-inclusive coverage on 3.13. Sphinx 9.2 built with warnings treated as errors. Built and installed the wheel in isolation; source-swap check correctly returned 1 for a fixture needing changes.
- Remaining: validate GitHub Actions and Docker builds live, review unlocked build-system and container dependencies separately, and extend the Terraform/OpenTofu syntax corpus for future parser updates.

## Policy and GitHub backlog update

- Implemented `check`, strict `.tfutility.toml` configuration, JSON and SARIF diagnostics, optional `modulepin` and `registryhosts` rules, and read-only `inventory` with effective migration expiry and status. Existing standalone checks use shared rule functions. Arbitrary third-party plugin loading is not implemented; extend the built-in policy layer first.
- GitHub issue #1: preserve inline version comments across local/remote source swaps. Implemented for standalone version attributes with HCL `#` or `//` inline comments, using a temporary marker. Tested LF and CRLF, repeated local swaps, and restoration.
- Open Dependabot PRs #33 (pre-commit), #36 (coverage), #37 (python-hcl2), #38 (pytest), #39 (argcomplete) propose older versions than the locally tested dependency update. They are superseded locally; recommend closing them after the replacement changes are merged. No GitHub issues or PRs have been modified.
- Remaining: expand address classification and syntax compatibility tests, validate SARIF ingestion and release workflows in GitHub, and decide whether external plugin support is needed.

## PyPI release recovery (2026-12-03)

Release v1.3.0 was created successfully, but PyPI rejected the upload because the attestation identified `release.yml` rather than the registered Trusted Publisher `pypi.yml`. PyPI publishing now runs as a top-level workflow. The Release workflow records a tag artifact only when a new release is created; successful Release runs in this repository trigger the publisher, which verifies the tag against an existing published GitHub release. No new release means no upload.

Once the workflow fix is on main, recover v1.3.0 via GitHub Actions > Upload Python Package > Run workflow. Select main and enter `v1.3.0` as the tag. The workflow builds that tag, not the current branch. Keep the PyPI Trusted Publisher configured with workflow filename `pypi.yml` and GitHub environment `release`; attestations remain enabled. No version bump or replacement release tag is required. Use manual recovery only for a release whose distributions still need publishing.
