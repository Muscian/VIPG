# Build a VisionDeck release

The **VisionDeck release** workflow publishes two rolling releases.

| Channel | Publication | Download |
|---|---|---|
| Snapshot | Every push to `main`, including merges. GitHub lists it as a prerelease. | [Latest Snapshot](https://github.com/Muscian/VIPG/releases/tag/snapshot) |
| Stable | In **Actions → VisionDeck release**, run the workflow on `main` and select **stable** when a build is ready to promote. GitHub marks it as **Latest**. | [Latest Stable](https://github.com/Muscian/VIPG/releases/latest) |

Each channel keeps the same release page. The workflow builds and checks a replacement before updating the active build in the release notes. It then verifies the public downloads, moves the channel tag to the build commit, and removes the previous assets. Commit-specific filenames let the installer find the right package while publication is in progress.

A merge to `main` queues a Snapshot run for the exact commit created by the merge. Runs wait in the Snapshot queue when merges happen close together. A run that fails its checks leaves the current build active. Rerunning an older commit leaves a newer active Snapshot in place. Check the **VisionDeck release** run for the merge to confirm publication.

## Build locally

Run from the repository root with Python 3.12 and Node.js installed.

```bash
python3 -m pip install -e '.[distribution]'
python3 scripts/package-distribution.py build/distribution
```

Choose a new destination directory. The build renders the installation guide as a dark HTML page and includes it in the runtime package. The `release` directory contains three files.

| File | Purpose |
|---|---|
| `Install-VisionDeck.desktop` | Desktop Mode launcher |
| `VisionDeck-SteamOS.tar.gz` | Runtime with the standalone Gaming Mode panel, verified by the launcher |
| `VisionDeck-Decky.zip` | Optional Decky package for **Install plugin from ZIP** |

The default local build makes a versioned launcher. Use `--channel snapshot` or `--channel stable` to build a launcher for a rolling channel. It fetches that channel's current runtime and uses the checksum in GitHub's release metadata.

To test before publishing, copy the launcher and tarball from the same build to **Downloads** on the Steam Deck. On a fresh installation, the launcher can use the local package if its SHA-256 checksum matches.

## Desktop and Decky updates

The Stable and Snapshot desktop launchers fetch the runtime and Decky ZIP from the same active release. The installer verifies both SHA-256 checksums before applying an update. It saves the current ZIP in `Downloads/VisionDeck/VisionDeck-Decky.zip`. If the installed runtime is already current, the launcher checks the saved ZIP and downloads it again if needed.

Decky Loader handles plugin installation and confirmation in its Gaming Mode interface. The Decky CLI's deploy command is for development over SSH. For release ZIPs, use Decky's built-in **Install Plugin from ZIP File**. A catalog listing lets Decky handle plugin updates through its usual store flow. [Decky Loader installation and plugin updates](https://github.com/SteamDeckHomebrew/decky-loader#getting-started) · [Decky CLI](https://github.com/SteamDeckHomebrew/cli)

Once the refreshed VisionDeck panel is installed, it can use a runtime updated by the desktop installer through the v1 API. A desktop-managed runtime stays in place if the panel carries a different bundled revision. On a Decky-managed installation, the bundled runtime is still set up from the panel when needed.

## Decky Plugin Store

The generated `decky-source` tree contains the manifests, panel source, license notices, and service package. Push it to a distribution branch and pin its public commit as the `plugins/VisionDeck` submodule in the Decky catalog. For another release, update the Python and npm versions and regenerate the tree.

The store's submission template asks which dependencies are native and whether the plugin works on SteamOS Stable and Beta. The Vulkan and capture libraries are dynamically linked, so reserve the Preview checkbox for a third-party test report. The plugin README describes the test flow. [Submission template](https://github.com/SteamDeckHomebrew/decky-plugin-database/blob/main/.github/PULL_REQUEST_TEMPLATE/plugin_addition.md) · [Plugin README](DECKY.md)

Use Decky settings to remove the plugin. To remove the user service as well, run `scripts/uninstall-steamos.sh` from the source tree. Your profiles are preserved.
