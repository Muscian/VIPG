# Steam Deck distribution

VisionDeck has two installation entry points for x86_64 SteamOS. Both prepare the same standalone panel, user service, speech models, and 32-bit and 64-bit Vulkan layers. First-time setup requires internet access. Profiles stay in the user's configuration directory.

## Desktop Mode

The **Install VisionDeck** launcher opens from Dolphin. It provides an **Update** button when a runtime is installed and resolves the current build from the launcher's GitHub release channel. It asks for confirmation, shows progress during downloads, and verifies the release package's SHA-256 checksum before extracting it. After starting the service, it offers a voice test and links to the installation guide. A failed setup shows the log path. Reopening the launcher retries setup. Decky Loader has its own installer.

## Release channels

Snapshot is a rolling GitHub prerelease published on pushes to `main`. Stable is a rolling GitHub release promoted manually. Each channel keeps its tag, uses commit-specific assets, and identifies its active build in the release notes. A replacement becomes active after its assets have been uploaded and verified. The installer verifies the runtime checksum from GitHub before applying the update. The desktop launcher checks the runtime and Decky ZIP against the same active build before applying an update. It saves the verified ZIP in the VisionDeck folder under Downloads. Missing or invalid release data leaves the current installation and saved ZIP in place.

## Gaming Mode

The Snapshot and Stable installer starts the standalone panel by default. The panel follows foreground games using Gamescope. Launch options and a compatible controller layout are only needed for the optional fullscreen zoom. With Decky Loader, the player can also open VisionDeck with **…** and select **Set up VisionDeck**. The ZIP includes the runtime and user installer. The Decky panel provides a retry action, a voice test, and the Vulkan launch option for the current user account. [SteamOS specification](04-steamos-constraints.md)

The Decky panel can use a desktop-managed runtime through the v1 API across builds. Decky-managed installations keep the bundled setup flow.

The generated store tree puts the required files at the root for the Decky builder. The source is maintained in this repository. The catalog submodule pins a public commit of the generated tree.

## Acceptance

| Test | Expected result |
|---|---|
| Desktop Mode on a fresh account | Confirm setup in Dolphin and hear the voice test without opening Konsole. Verify the dialogs with enlarged text in Plasma. |
| Decky in Gaming Mode | With Decky Loader present, use the controller to set up VisionDeck and test the voice. |
| Standalone panel in Gaming Mode | After installing, launch two games with empty launch options, open VisionDeck with the four grips, and verify the profile follows focus. Repeat after returning from Desktop Mode. |
| Disconnect and reconnect the network | Show the error and log path. Once reconnected, retry setup and verify profiles are intact. |
| Update an earlier installation | Show **Update**, fetch the currently active build in the launcher's channel, and keep profiles and launcher paths. Record the new revision after the service and standalone panel start. Place the matching Decky ZIP in Downloads. Reopening **Update** with the same healthy revision does not reinstall it. |
| Vulkan game | Add the optional Vulkan launch option, restart the game, and verify a regional filter applies. Check rectangle selection and the per-game carousel. With the right trackpad set to **As Mouse**, check zoom, pan, and pointer recovery. |
| Decky review | Test on SteamOS Preview because the package includes dynamically linked native libraries. Record maintainer tests on Stable and Beta as well. |
