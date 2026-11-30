# Build a VisionDeck release

Open **Actions → VisionDeck release** and run the workflow on `main`. It tests the project, builds all three packages, and verifies the assets it uploads to the release draft. Select **Publish** to make the release public after those checks. The workflow then verifies the public download links and checksums.

Pushing a tag that matches the version in `adapters/ui-decky/package.json` also runs the workflow and publishes the verified release. The tag starts with `v`, such as `v0.2.0-alpha.1`. A version with a prerelease suffix is marked as a prerelease.

## Build locally

Run from the repository root with Python 3.12 and Node.js installed.

```bash
python3 scripts/package-distribution.py build/distribution
```

Choose a destination directory that does not already exist. The `release` directory contains three files.

| File | Purpose |
|---|---|
| `Install-VisionDeck.desktop` | Desktop Mode launcher |
| `VisionDeck-SteamOS.tar.gz` | Runtime package that the launcher downloads and verifies |
| `VisionDeck-Decky.zip` | Decky test package for **Install plugin from ZIP** |

Attach all three files to the same GitHub release when uploading manually. Keep the launcher and runtime filenames as generated. The launcher verifies the runtime package against the checksum embedded at build time.

To test before publishing, copy the launcher and tarball from the same build to **Downloads** on the Steam Deck. The launcher uses the local package if the SHA-256 checksum matches.

## Decky Plugin Store

The generated `decky-source` tree contains the manifests, panel source, license notices, and service package. Push it to a distribution branch and pin its public commit as the `plugins/VisionDeck` submodule in the Decky catalog. For another release, update the Python and npm versions and regenerate the tree.

The store's submission template asks which dependencies are native and whether the plugin works on SteamOS Stable and Beta. The Vulkan and capture libraries are dynamically linked, so reserve the Preview checkbox for a third-party test report. The plugin README describes the test flow. [Submission template](https://github.com/SteamDeckHomebrew/decky-plugin-database/blob/main/.github/PULL_REQUEST_TEMPLATE/plugin_addition.md) · [Plugin README](DECKY.md)

Use Decky settings to remove the plugin. To remove the user service as well, run `scripts/uninstall-steamos.sh` from the source tree. Your profiles are preserved.
