# VisionDeck repository instructions

## Merge every implementation iteration

Integrate each implementation iteration with the current `main` and run the repository tests before merging. Run `python -m pytest -q` and the build or validation commands for the components you changed. Resolve failures and rerun the affected checks.

Once the tests pass, merge the iteration into `main` using the repository's permitted merge flow. Verify that `origin/main` contains the changes before reporting completion. If a required check or merge permission blocks integration, report the blocker.
