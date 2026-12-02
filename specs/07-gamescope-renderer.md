# Automatic Gamescope rendering

VisionDeck uses the loaded Vulkan layer when it recognizes it in the focused game's process. In Gaming Mode, when the focused Xwayland game has no VisionDeck Vulkan layer, the daemon can apply the same visual profile to the game's image in Gamescope. This permits native OpenGL games without changing their launch options. The Vulkan launch wrapper remains available. The compositor fallback requires the Gamescope ReShade protocol and a resolvable game window.

## Design

- Share the existing uniform layout and shader functions. A single compositor technique runs global settings, regional filters, then the view. The same frame coordinates drive regions, preview, and zoom.
- Select the backend from the live Gamescope focus and the Xwayland window owner's mappings. Require the focused game to match the daemon's selected profile. Prefer the Vulkan layer when loaded and keep its uniforms neutral while the compositor owns the output.
- Match the Wayland socket to the Gamescope session's Xwayland peer. Send changed vectors through ReShade and select the installed effect through Gamescope's X11 root property after the initial uniform update. Enable the effect only while a filter, magnifier, or preview needs it. Release it on focus change and service exit. The service also clears its effect after an abnormal exit.
- Preserve any other compositor ReShade effect. Report the current backend in health and state so the panel can enable rectangle selection and zoom through either renderer. Trackpad panning retains the Xwayland pointer requirements.

## Verification

1. Validate protocol discovery, binary uniform encoding, ordered updates, and cleanup with a compositor fixture.
2. Verify automatic selection on focus changes, Vulkan precedence, and panel input through both backends. Render a fixture through the shared technique and validate effect pixels and transient views.
3. Build the SteamOS and Decky packages and verify Snapshot publishes the tested revision.
4. On Steam Deck, verify the ReShade protocol and Wagotabi's native OpenGL build. Measure frame time with the compositor effect inactive and with regional filters enabled.
