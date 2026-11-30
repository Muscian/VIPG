# Install VisionDeck on Steam Deck

VisionDeck is an open-source alpha. The first installation needs internet access to download Python dependencies, OCR models, and voices.

Already installed and tested the voice? [Use VisionDeck in a game](#use-visiondeck-in-a-game).

## Install VisionDeck

### Desktop Mode

1. In Steam, select **Power → Switch to Desktop**.
2. Download the **Install-VisionDeck** launcher from your chosen release into **Downloads**. Open it from Dolphin and select **Install**. If Plasma asks whether to run the launcher, confirm that it came from VisionDeck and select **Execute**. [Latest Snapshot](https://github.com/Muscian/VIPG/releases/tag/snapshot) · [GitHub Releases](https://github.com/Muscian/VIPG/releases)
3. Select **Test voice** and listen for the test sentence. To open the panel with the controller, set up Decky Loader and install the VisionDeck plugin. [Decky Loader installation](https://github.com/SteamDeckHomebrew/decky-loader#installation)

### Update in Desktop Mode

Keep the current launcher and reopen it when you want an update. Once VisionDeck is installed, the launcher shows **Update**. It checks the latest build in its channel, keeps your game profiles, and saves the matching Decky ZIP in **Downloads → VisionDeck**. Use **Open ZIP folder** to find it. Use the Stable launcher for promoted builds or the Snapshot launcher for changes merged to `main`. The earlier alpha launcher was pinned to its release. Download the new launcher once to get the **Update** button.

### Gaming Mode with Decky

1. If you used the Stable or Snapshot desktop installer, find **VisionDeck-Decky.zip** under **Downloads → VisionDeck**. You can also download the ZIP from the release directly. Keep the file zipped. [GitHub Releases](https://github.com/Muscian/VIPG/releases)
2. In Gaming Mode, open **… → Decky → Settings**. Enable **Developer mode** in **General**. In **Developer → Third-Party Plugins**, select **Browse** under **Install Plugin from ZIP File** and choose the downloaded ZIP.
3. Open **… → Decky → VisionDeck**. Select **Set up VisionDeck** if prompted. Once setup finishes, select **Test voice**.

The store listing requires Decky's approval.

Both methods keep your profiles when you update. Install the current ZIP once to let the panel keep working as the desktop installer updates the service. To pick up a change to the panel itself, install the saved ZIP in Decky. If setup fails, check your connection and available disk space, then try again.

## Use VisionDeck in a game

### Read the screen

1. Start a game and pause on a menu or dialogue with visible text.
2. Press **…** on the Steam Deck and open **Decky → VisionDeck**. Choose **Read full screen** to hear the text. Screen reading can be used without adding any Steam launch options.
3. To focus on subtitles, open **Screen regions → Subtitles (OCR)** and adjust the rectangle to cover the subtitle area. Choose **Read region now** to check the region, or turn on **Read subtitles automatically**. The panel also lets you set the voice language and speech rate.

To read with the menu closed, open **Game → Controller → Edit Layout → Back Grips**, bind **Keyboard → F8** to L4 or R4, and save the layout. **Read subtitles automatically** samples the region every 750 ms by default.

### Enable visual filters

1. Close the game. In the Steam library, open **Game → ⚙ → Properties → General → Launch Options**.
2. Enter the line shown under **Visual filters → Enable filters for a game** in VisionDeck. For a standard Steam Deck account, the line is:

```text
"/home/deck/.local/share/visiondeck/launch" %command%
```

3. Start the game again. Open **… → Decky → VisionDeck** and choose **Visual filters → Apply preset → High contrast**. You can also try **Subtitle magnifier**, **Edge enhancement**, or **Color vision correction**.

Keep any existing launch arguments and use `%command%` once. The launcher selects the VisionDeck configuration and disables the system vkBasalt layer for that process. Filters require a Vulkan renderer. Proton can use DXVK for Direct3D 9–11 or VKD3D-Proton for Direct3D 12.

**Anti-cheat.** Check whether the game allows post-processing layers before enabling them. Remove the launch option to play with the layer off.

### Adjust your game profile

Check that the panel shows **Profile steam-…** for the active title. Changes are saved to the profile shown in the panel. Under **Screen regions**, select **Dynamic zone 1** to change the first local filter. Move a full-width region by reducing its width first. Percentages are relative to the upper-left corner. The magnifier has independent source and destination rectangles that you can also adjust from the CLI.

![A subtitle region at the bottom of the screen and a bordered magnified copy above it](regions.svg)

## Use the CLI

```bash
VD="$HOME/.local/share/visiondeck/venv/bin/visiondeck"
"$VD" state
"$VD" context global
"$VD" patch '{"reader":{"language":"en","interval_ms":900}}'
"$VD" context auto
"$VD" read --full
"$VD" speak 'Voice test'
"$VD" cancel
"$VD" preset magnifier
"$VD" patch '{"visual":{"magnifier":{"source":{"x":0.1,"y":0.72,"width":0.8,"height":0.2},"zoom":2.25}}}'
```

To configure a game outside a session, select it with `"$VD" context steam-123` or `"$VD" context exe-retroarch`. Make your changes, then return to automatic selection with `"$VD" context auto`. The profile file appears after the first change. If zones overlap, the first zone in the list takes priority. Edge intensity ranges from 0 to 1, and the available kernels are `sobel` and `laplacian`.

## EmuDeck and RetroArch

For a standalone Vulkan emulator, add the launch option to the Steam shortcut created by Steam ROM Manager. To use the RetroArch preset, select the **vulkan** video driver, save, and restart RetroArch. Generate the extra configuration.

```bash
~/.local/share/visiondeck/emudeck
retroarch --appendconfig "$HOME/.config/visiondeck/retroarch.cfg"
```

For RetroArch installed via Flatpak:

```bash
flatpak run --filesystem="$HOME/.config/visiondeck:ro" \
  --filesystem="$HOME/.local/share/visiondeck/shaders:ro" \
  org.libretro.RetroArch --appendconfig "$HOME/.config/visiondeck/retroarch.cfg"
```

Add `--appendconfig "/home/deck/.config/visiondeck/retroarch.cfg"` to your existing RetroArch launcher arguments and keep your core and ROM paths. The Flatpak needs access to both directories and the host loopback interface. You can also load `visiondeck.slangp` from **Quick Menu → Shaders → Load Preset**. Under **Settings → Input → Hotkeys**, bind **AI Service** to send a screenshot to VisionDeck for narration. If RetroArch's own narrator is enabled, turn it off to avoid duplicate speech. Adjust the Slang preset's contrast and edges in RetroArch. Use the Decky panel for vkBasalt sessions.

## Troubleshooting

| Symptom | What to check |
|---|---|
| The panel reports a connection error | Run `systemctl --user restart visiondeck-daemon.service` and check `journalctl --user -u visiondeck-daemon.service -n 60`. |
| Capture shows a black screen | Check `visiondeck health` after a read. In Gaming Mode it should report `pipewire`. Use `pw-dump` to find the Gamescope Video/Source node. X11 capture may show only Xwayland windows. |
| The session needs a specific PipeWire node | Add `VISIONDECK_PIPEWIRE_NODE=42` to `~/.config/visiondeck/session.env`, using the actual node ID. Restart the service and check the ID again after changing sessions. |
| Wayland Desktop Mode returns no image | grim requires a compositor that exposes screencopy. X11 sessions use XCB. From the intended session, run `systemctl --user import-environment DISPLAY WAYLAND_DISPLAY XAUTHORITY` and restart the service. |
| F8 does nothing | Check the game's controller layout and the `input` field in the health output. On Xwayland, VisionDeck listens on the available Steam and game displays. If Wayland reserves the key, use the panel button. |
| The profile shows `global` | Check `xprop -root GAMESCOPE_FOCUSED_APP_GFX` on the main Gaming Mode display. You can also select the AppID explicitly from the CLI. |
| Filters are missing | Verify the renderer uses Vulkan, apply a preset, and restart the game after adding the launch option. The layer reads subsequent changes during play. |
| OCR is slow or confuses text with the background | Tighten the region around the text and increase the interval. The first read loads the models. Stylized letters, outlines, and animated text can affect accuracy. |
| The voice is silent | Run `visiondeck speak 'Voice test'`, check `tts_error` in the health output, and verify your audio output device. A missing voice falls back to `espeak-ng`. Playback uses `pw-play` or `aplay`. |
| Port 17865 is in use | Identify the process with `ss -ltnp`. Free the port or close the second instance before restarting the service. |
| A download failed | Reopen the installer once connected. Setup reuses models whose SHA-256 checksums already match. |

## Verification

Linux validation covered profiles, deduplication, IPC, events, and manual read priority. It also built the UI, recognized text with RapidOCR, and synthesized WAV audio in both languages. The capture test cropped an 80 × 60 region from a 160 × 120 PipeWire source. With Mesa lavapipe, Xvfb, and a 64-bit Vulkan process, the three shaders loaded and changed pixels during play. The i686 library was cross-compiled. Installation was tested in isolated directories with a substitute service manager, and the unit was checked with systemd-analyze. Reinstalling and uninstalling preserved an AppID profile and pre-existing vkBasalt settings. An end-to-end RetroArch test recognized a Spanish prompt meaning “Continue the mission” and produced a 22,050 Hz WAV. Both Slang preset stages were compiled and validated as SPIR-V.

For hardware acceptance, launch a native Vulkan game, a Proton/DXVK game, a Proton/VKD3D game, and an EmuDeck ROM. In each case, check the AppID with the Quick Access Menu open and closed. Adjust the magnifier, trigger F8, and verify a subtitle change. Record SteamOS and Decky versions, game architecture, and capture backend. Compare frame times and power consumption in the same scene with automatic reading on and off. Physical validation, including speaker playback and 32-bit Vulkan execution, is pending.

## Uninstall

```bash
./scripts/uninstall-steamos.sh
```

Your profiles remain in `~/.config/visiondeck/profiles/`. Remove the Steam launch option and the additional RetroArch argument from any shortcuts you configured. If Decky manages the plugin directory, remove VisionDeck from Decky settings.

## Install from source

In Steam, select **Power → Switch to Desktop**. Open the repository folder in Dolphin, right-click, and choose **Open Terminal Here**.

```bash
./scripts/install-steamos.sh
systemctl --user status visiondeck-daemon.service --no-pager
~/.local/share/visiondeck/venv/bin/visiondeck health
```

The script verifies native libraries, sets up Python 3.12 and a virtual environment, installs RapidOCR, and downloads the Latin-script recognizer and the English and Spanish voices. Model downloads are checked against SHA-256 hashes, and the installer retrieves the voice model cards. If npm is available, it builds the panel using the lockfile. Otherwise, it uses the bundled build. You can rerun the installer to update while keeping your profiles.

| Path under your home directory | Contents |
|---|---|
| `.local/share/visiondeck/` | Environment, models, shaders, launcher, and VisionDeck.zip |
| `.config/visiondeck/profiles/` | Global and per-game overrides |
| `.config/vkBasalt/visiondeck.conf` | VisionDeck shader configuration |
| `.local/share/vulkan/implicit_layer.d/visiondeck-*.json` | 32-bit and 64-bit manifests |
| `.config/systemd/user/visiondeck-daemon.service` | User service |
| `homebrew/plugins/VisionDeck/` | Quick Access Menu plugin |

If the installer says Decky manages the plugin directory, turn on **Developer mode** and use **Install plugin from ZIP** with `~/.local/share/visiondeck/VisionDeck.zip`. Return to Gaming Mode or reload the plugin from Decky settings.
