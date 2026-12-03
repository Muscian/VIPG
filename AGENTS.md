# VisionDeck repository instructions

## Merge every implementation iteration

Integrate each implementation iteration with the current `main` and run the repository tests before merging. Run `python -m pytest -q` and the build or validation commands for the components you changed. Resolve failures and rerun the affected checks.

Once the tests pass, merge the iteration into `main` using the repository's permitted merge flow. Verify that `origin/main` contains the changes before reporting completion. If a required check or merge permission blocks integration, report the blocker.

## Tests on the owner's Steam Deck

For hardware work in a configured Codex Cloud task, run `scripts/deck-test cloud-deck doctor` first from the authorized outer executor. The Cloud VPN is on the platform proxy. Use the existing `cloud-deck` target for deploy, status, events, control, frame and verify-zoom. Follow [Cloud setup](docs/CODEX_CLOUD_DECK.md) and [hardware checks](docs/DECK_TESTING.md). Use one hardware session at a time. Report the deployed commit, hardware result and evidence location. If connectivity is unavailable, report the failing stage separately from local pytest results.
