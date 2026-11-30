# Third-party components

The MIT license covers VisionDeck's original code. Dependencies and models retain their authors' terms.

| Component | Source and notices |
|---|---|
| Modified graphics layer | Georg Lehmann's vkBasalt at commit 4f97f09ffe91900e6ca136cc26cf7966f8f6970d, with VisionDeck uniform support. It includes the ReShade compiler and third-party shaders. [vkBasalt](https://github.com/DadSchoorse/vkBasalt) · [Bundled notices](../adapters/visual-vkbasalt/native/licenses) |
| API bundled with the plugin | [Decky API license](../adapters/ui-decky/DECKY-API-LICENSE) |
| RapidOCR and ONNX Runtime | Installed into the virtual environment. The Latin-script recognizer comes from the RapidAI v3.10.0 catalog. [RapidOCR](https://github.com/RapidAI/RapidOCR) |
| Piper | Installed into the virtual environment as a separate dependency. [Piper](https://github.com/OHF-Voice/piper1-gpl) |
| Voices | Downloaded from a pinned revision of rhasspy/piper-voices. DaveFX references a CC0 dataset and Lessac references the Blizzard Challenge 2013 terms. The installer saves the model cards next to the ONNX files. [DaveFX](https://huggingface.co/rhasspy/piper-voices/blob/7d1912925c997866f80a3948d2122926c87a6058/es/es_ES/davefx/medium/MODEL_CARD) · [Lessac](https://huggingface.co/rhasspy/piper-voices/blob/7d1912925c997866f80a3948d2122926c87a6058/en/en_US/lessac/medium/MODEL_CARD) |
