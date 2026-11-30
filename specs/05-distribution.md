# Steam Deck distribution

VisionDeck has two installation entry points for x86_64 SteamOS. Both prepare the same user service, speech models, and 32-bit and 64-bit Vulkan layers. First-time setup requires internet access. Profiles stay in the user's configuration directory.

## Desktop Mode

The **Install VisionDeck** launcher opens from Dolphin. It asks for confirmation, shows progress during downloads, and verifies the release package's SHA-256 checksum before extracting it. After starting the service, it offers a voice test and links to the installation guide. A failed setup shows the log path. Reopening the launcher retries setup. Decky Loader has its own installer.

## Gaming Mode

With Decky Loader installed, the player opens VisionDeck with the **…** button and selects **Set up VisionDeck**. The ZIP includes the service files and user installer. The panel provides a retry action, a voice test, and the launch option for the current user account. The Vulkan layer is enabled separately for each game. [SteamOS specification](04-steamos-constraints.md)

The generated store tree puts the required files at the root for the Decky builder. The source is maintained in this repository. The catalog submodule pins a public commit of the generated tree.

## Acceptance

| Test | Expected result |
|---|---|
| Desktop Mode on a fresh account | Confirm setup in Dolphin and hear the voice test without opening Konsole. Verify the dialogs with enlarged text in Plasma. |
| Decky in Gaming Mode | With Decky Loader present, use the controller to set up VisionDeck and test the voice. |
| Disconnect and reconnect the network | Show the error and log path. Once reconnected, retry setup and verify profiles are intact. |
| Update an earlier installation | Keep profiles and launcher paths. Record the new version once the service responds. |
| Vulkan game | Add the indicated launch option, restart the game, and verify a preset applies from the panel. |
| Decky review | Test on SteamOS Preview because the package includes dynamically linked native libraries. Record maintainer tests on Stable and Beta as well. |
