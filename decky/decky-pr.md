# Add VisionDeck to Plugin Store

VisionDeck is an open-source alpha for players with low vision. Lucas Musciano, a developer and gamer with a visual impairment, started it to get back to playing his favorite games and share the tools with other players.

VisionDeck can magnify part of a Vulkan game, increase contrast or enhance edges in a selected region, and read on-screen text aloud. OCR and speech run on the Deck. The first-run setup in Gaming Mode downloads Python dependencies and speech models and starts a user service. Visual filters can be enabled per game.

vibrantDeck adjusts display saturation, and Decky Translator uses screen OCR for translation. VisionDeck adds a regional magnifier and local spoken reading, with per-game screen regions and presets. [vibrantDeck](https://github.com/libvibrant/vibrantDeck) · [Decky Translator](https://github.com/cat-in-a-box/Decky-Translator)

[Project source](https://github.com/Muscian/VIPG) · [Alpha test ZIP](https://github.com/Muscian/VIPG/releases/tag/v0.2.0-alpha.1) · [Pinned Decky build and test instructions](https://github.com/Muscian/VIPG/tree/84522e966c8df81c4d125225bde1e8819319fc3b)

## Task Checklist

### Developer

- [ ] I am the original author or an authorized maintainer of this plugin.
- [ ] I have abided by the licenses of the libraries I am utilizing, including attaching license notices where appropriate.
- [ ] Generative AI was NOT used to write a majority of the code I am submitting.

The archive includes VisionDeck's MIT license, the LGPL 2.1 license for the bundled Decky API, and notices for the native libraries. Codex assisted with the distribution work and this draft. The maintainer's attestations are pending. [Third-party notices](https://github.com/Muscian/VIPG/blob/main/docs/THIRD_PARTY.md)

### Plugin

- [ ] I have verified that my plugin works properly on the Stable and Beta update channels of SteamOS.
- [x] I have verified my plugin is unique or provides more/alternative functionality to a plugin already on the store.

### Backend

- **No** — The Decky bridge and user service are both Python.
- **Yes** — The vkBasalt layer and PipeWire capture library have dynamically linked dependencies.
- **No** — VisionDeck's custom native libraries are dynamically linked.

### Community

- [ ] I have tested and left feedback on two other [pull requests][pulls] for new or updating plugins.
- [ ] I have commented links to my testing report in this PR.

## Testing

- [ ] Tested by a third party on SteamOS Preview update channel.

The official Decky CLI built the ZIP and all 17 repository tests passed on Linux. On SteamOS Preview, install the ZIP, open VisionDeck in Gaming Mode, and select **Set up VisionDeck**. Select **Test voice**, read a text region, and navigate the panel with the D-pad. For visual filters, follow **Enable filters for a game**, restart a Vulkan game, and try **High contrast**. Reopen the game to confirm the profile is preserved.

[pulls]: https://github.com/SteamDeckHomebrew/decky-plugin-database/pulls
