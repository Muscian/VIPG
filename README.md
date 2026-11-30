# VisionDeck for Decky

VisionDeck is an open-source alpha for players with low vision. Lucas Musciano, a developer and gamer with a visual impairment, started the project to get back to playing his favorite games and share what helps with other players.

VisionDeck can magnify part of a Vulkan game, enhance contrast and edges, and read on-screen text aloud. Text recognition and speech run on the Deck. [Source, installation guide in Spanish, and issue tracker](https://github.com/Muscian/VIPG).

## First run

Open **… → Decky → VisionDeck** in Gaming Mode. Select **Preparar VisionDeck** while connected to the internet. Setup downloads the voices and Python dependencies and starts a user service. When the panel is ready, select **Probar voz** and listen for the test sentence.

For visual filters, open **Activar filtros en un juego** in the panel. Enter the displayed line in that game's Steam launch options and restart the game. Back in the panel, select a preset such as **Alto contraste**. The screen reader can also be tested without enabling the Vulkan layer.

## Testing

Test on a Steam Deck with Decky Loader and SteamOS Preview. Start with a new VisionDeck installation or remove a previous test installation before testing the first-run flow.

1. Install the plugin, open its panel, then prepare VisionDeck. Keep the Deck connected until the reader controls appear.
2. Try **Probar voz**, read a region with text, and check that you can navigate the controls with the D-pad.
3. Enable the filters on a Vulkan game, choose **Alto contraste**, and verify that the effect is visible. Relaunch the game and confirm your profile is still selected.
4. When updating, check that your game profiles survive and that the test voice still plays.

The plugin runs as the Deck user. Its runtime includes native, dynamically linked Vulkan and PipeWire libraries. The plugin archive includes the MIT notices for VisionDeck and Decky's API. Notices for the native libraries are included in the runtime archive.
