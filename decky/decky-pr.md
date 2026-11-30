# Add VisionDeck to Plugin Store

VisionDeck is an open-source alpha for players with low vision. Its author, Lucas Musciano, is a developer and gamer with a visual impairment who started the project to get back to playing his favorite games and share the tools with anyone who needs them.

Players can magnify a region of a Vulkan game, enhance contrast and edges, or hear on-screen text without sending screenshots off the device. The plugin ships the user service and native libraries. On first run in Gaming Mode, it asks the player to prepare VisionDeck and downloads its Python dependencies and speech models. The setup keeps changes in the SteamOS user account.

[Project and source](https://github.com/Muscian/VIPG) · [Plugin build and Steam Deck test steps](https://github.com/Muscian/VIPG/tree/67cb14ffce0c2bfb3a33c7c2a355fd94f7beb501)

## Task Checklist

### Developer

- [ ] I am the original author or an authorized maintainer of this plugin.
- [ ] I have abided by the licenses of the libraries I am utilizing, including attaching license notices where appropriate.
- [ ] Generative AI was NOT used to write a majority of the code I am submitting.

This draft was prepared with AI assistance. The maintainer's confirmations are pending.

### Plugin

- [ ] I have verified that my plugin works properly on the Stable and Beta update channels of SteamOS.
- [ ] I have verified my plugin is unique or provides more/alternative functionality to a plugin already on the store.

### Backend

- **Yes** — The plugin and user service are written in Python. The runtime also contains native Vulkan and PipeWire components.
- **Yes** — The modified vkBasalt layer and PipeWire capture library have dynamically linked dependencies.
- **No** — The custom libraries are dynamically linked.

### Community

- [ ] I have tested and left feedback on two other pull requests for new or updating plugins.
- [ ] I have commented links to my testing report in this PR.

## Testing

- [ ] Tested by a third party on SteamOS Preview update channel.

The official Decky CLI compiled the package in Linux. Testing on Steam Deck is pending. With the plugin installed, open its panel in Gaming Mode, select **Preparar VisionDeck** and then **Probar voz**. Try reading a region containing visible text. To test filters, follow **Activar filtros en un juego**, restart a Vulkan game, and select **Alto contraste**.
