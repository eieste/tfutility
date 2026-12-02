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

Python 3.14, Docker image builds, pre-commit integration and GitHub release/publishing jobs still need live validation. No release was published. Dependency CVE status has not been checked against a current advisory database.

## Remaining maintenance work

- Upgrade python-hcl2 independently: it is still pinned to 4.3.5 because source positions depend on its parser API. Add a representative Terraform/OpenTofu syntax corpus before migrating. Modernize and lock the development dependency set after testing on both Python versions.
- Confirm the release workflow in a controlled release, including GitHub repository permissions and the existing PyPI trusted publishing environment. Decide whether to add a documented manual republish procedure. Update semantic-release and action versions after checking compatibility.
- Resolve the existing flatdev documentation/configuration discrepancy: the README describes a required `FLATDEV_IMAGE` environment variable, while the current Compose file specifies an image directly. The existing local Dev Container changes were not modified.
- File replacement is atomic per file, not across a set of files. Preserve permissions but do not claim preservation of all filesystem metadata. Consider a rollback strategy and further symlink/permission tests if needed.
- Remote-source checks are static heuristics, not full validation of module addresses or a guarantee of version pinning. Define supported address forms and test them explicitly.

## Proposed features (not implemented)

1. JSON and SARIF diagnostics with stable rule IDs, file and line information for integration with CI and editors.
2. Project configuration for exclusions, date policies and module source rules, with a single command to run all checks.
3. Separate source pinning rule for Git refs and registry version constraints, plus an optional policy for allowed registry hosts.
4. An inventory and expiry report for modules, import and moved blocks; never automatically remove infrastructure migration blocks based on age alone.
5. Support for additional Terraform/OpenTofu block types and syntax, with an explicit compatibility matrix and fixture-based tests.
