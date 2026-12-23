# AgentStateBench 0.1.1 release checklist

This checklist prepares the Alpha foundation release for a repeatable public release.

## Repository readiness

- [x] Set the package and CLI version to `0.1.1`.
- [x] Add the `0.1.1` changelog entry.
- [x] Keep the offline test suite and optional integration suite separate.
- [x] Document the adapter contract, security scenarios, performance fixture, and contributor workflow.
- [x] Keep the source distribution, wheel, schemas, examples, and documentation in the build inputs.
- [ ] Run `backend/scripts/verify.ps1` on Windows and `backend/scripts/verify.sh` on Linux/macOS.
- [ ] Run `python -m build --sdist --wheel` and `python -m twine check dist/*` from `backend/` in a clean checkout.

## GitHub and package publishing

- [ ] Push the release branch and review the complete commit history.
- [ ] Confirm the repository trusted publisher is configured for the PyPI project.
- [ ] Create a Git tag `v0.1.1` from the release commit.
- [ ] Create a GitHub Release for `v0.1.1` and publish it to trigger `.github/workflows/release.yml`.
- [ ] Confirm the workflow build, metadata checks, and PyPI publication succeed.
- [ ] Install the published package in a clean environment and run `agentstatebench demo`.

## Post-release smoke check

- [ ] Validate the generated demo report with `agentstatebench validate-report --strict`.
- [ ] Confirm the HTML report, history artifact, and package metadata are present.
- [ ] Move any remaining work into the next `Unreleased` changelog section.
