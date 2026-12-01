# Regional filters and in-game profiles

Each game has a persisted visual configuration. It includes an ordered list of up to eight independently enabled filter instances. Each instance covers the full frame or a normalized rectangle. Repeating a filter type and overlapping rectangles are allowed. Existing global and per-game overrides, legacy visual settings, and reader settings retain their behavior. The standalone panel shows checkboxes for boolean settings.

## Profiles and controls

- The library stores named snapshots of visual settings independently of the game. Loading a snapshot copies it into the game's default. Saving uses the currently displayed visual settings.
- Every game has its own ordered list of library entries. Checking an entry appends it to the carousel. Unchecking removes it. The default is always first. With the panel closed, L4 moves backward and L5 moves forward, wrapping at the ends. This selection is temporary and the game starts with its default again after a focus change. Readers stay on the game's own settings.
- The four-grip chord retains priority. In the panel, the D-pad or left stick navigates, A selects, B goes back, and X repeats the narration. The corresponding grips also work. With the panel closed R4 and R5 keep the existing zoom controls. A carousel change preserves an active zoom. Edits to the default return to that configuration.
- Filter settings are a draft until saved. In the rectangle editor the left stick moves the top-left corner and the right stick moves the bottom-right corner. The panel gives way to a live frame with a black mask and a thick black-and-white dashed outline. A or R4 saves. B or R5 returns to the draft. Loss of focus or the control connection cancels the preview. Zoom and picture-in-picture are suspended visually during selection to match the original frame. The panel keeps its gamepad grab during selection.

## Render design

- Gamma and contrast use a continuous luminance curve. The protected band is unchanged. Shadows and highlights have independent gamma and contrast. Endpoints remain fixed, and the curve is monotonic.
- Edge enhancement offers Sobel, Scharr, and Laplacian with variable radius, threshold, strength, and black or white edges. The kernels use normalized magnitude and sample within the configured region.
- **Bright background contrast** is an experimental reduced-glare filter. Four off-center bilinear samples estimate local background luminance. A smooth threshold gates a negative luminance curve with adjustable peak output, so dark text on a bright panel can become light text on a dark background. The transform retains chroma direction within gamut. Small highlights, large glyphs, and textured scenes can produce missed detections or halos. The effect operates on SDR frame values and has no temporal state.
- Matching filters compose in list order on the center pixel after the legacy global and zone settings. Neighborhood operators share the input texture from before zone adjustments. This avoids a render pass per filter and keeps neighborhood cost local. Preview uses the final magnifier pass and writes no profile.
- The uniform file keeps its first 12 vectors compatible with earlier layer builds. New values carry the rectangle preview and three vectors per enabled filter. The layer reads a single snapshot for each presentation and accepts the earlier file size during transition. Installed games must restart after upgrading the layer and shaders.

## Verification

1. Validate bounds and parameter ranges, list replacement, compatibility with existing profiles, and persistence across restart.
2. Exercise save, load, carousel isolation and wraparound, stale edits, and release of the selection lease. Confirm a cancelled draft leaves disk unchanged.
3. Verify HID offsets, independent corner movement, clamping, chord priority, and zoom after switching profiles.
4. Render a fixture containing bright text panels, dark areas, strong edges, and overlapping regions. Verify the black mask and outline, untouched pixels, the protected luminance band, and text inversion.
5. On LCD and OLED Steam Decks, verify selection and grips through Steam Input, and compare GPU frame time with zero, one, and eight active filters. Review the experimental filter on text, highlights, and moving scenes before tuning it further.

## Research

- Gamma Control exposes black, midpoint, and white adjustments. VisionDeck provides a protected luminance interval with separate curves on either side. [Gamma Control](https://michelf.ca/projects/gamma-control/)
- Sobel and Scharr estimate first derivatives. Laplacian estimates a second derivative and uses fewer samples in the four-neighbor implementation. [OpenCV filtering](https://docs.opencv.org/4.x/d4/d86/group__imgproc__filter.html)
- Smart Invert preserves images and video on macOS. A Vulkan game frame supplies pixels without UI or text classification. Local adaptive thresholding provides a starting point for inferring background brightness. [Apple Smart Invert](https://support.apple.com/en-us/guide/mac-help/mchl11ddd4b3/mac) · [Bradley and Roth](https://www.tandfonline.com/doi/abs/10.1080/2151237X.2007.10129236)
