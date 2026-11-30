# Componentes de terceros

La licencia MIT cubre el código original de VisionDeck. Las dependencias y modelos conservan las condiciones de sus autores.

| Componente | Origen y avisos |
|---|---|
| Capa gráfica modificada | vkBasalt de Georg Lehmann, revisión 4f97f09ffe91900e6ca136cc26cf7966f8f6970d, con soporte de uniforms VisionDeck. Incluye el compilador ReShade y shaders de terceros. [Proyecto](https://github.com/DadSchoorse/vkBasalt) · [Avisos incluidos](../adapters/visual-vkbasalt/native/licenses) |
| API incluida en el bundle del plugin | [Licencia de Decky API](../adapters/ui-decky/DECKY-API-LICENSE) |
| RapidOCR y ONNX Runtime | Dependencias instaladas en el venv. El reconocedor latino procede del catálogo RapidAI v3.10.0. [RapidOCR](https://github.com/RapidAI/RapidOCR) |
| Piper | Motor instalado en el venv como dependencia separada. [Piper](https://github.com/OHF-Voice/piper1-gpl) |
| Voces | Descargadas del repositorio rhasspy/piper-voices en una revisión fija. DaveFX referencia un dataset CC0 y Lessac las condiciones de Blizzard Challenge 2013. El instalador guarda la ficha de cada voz junto al ONNX. [DaveFX](https://huggingface.co/rhasspy/piper-voices/blob/7d1912925c997866f80a3948d2122926c87a6058/es/es_ES/davefx/medium/MODEL_CARD) · [Lessac](https://huggingface.co/rhasspy/piper-voices/blob/7d1912925c997866f80a3948d2122926c87a6058/en/en_US/lessac/medium/MODEL_CARD) |
