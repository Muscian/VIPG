# VisionDeck

VisionDeck es un proyecto de código abierto en alfa para jugar con baja visión en Steam Deck. Lo empecé porque soy desarrollador, tengo una discapacidad visual y quería volver a jugar a mis juegos favoritos de forma sencilla. Quiero compartir lo que me ayuda con otras personas que también lo necesiten.

Con VisionDeck podés ampliar una parte de la imagen, aumentar el contraste, destacar bordes y escuchar el texto que aparece en pantalla. El reconocimiento de texto y la voz funcionan en la consola después de descargar los modelos.

— Lucas Musciano

## Instalar en Steam Deck

- **Modo Escritorio.** Cuando se publique el paquete alfa, descargá **Instalar VisionDeck** desde [Releases](https://github.com/Muscian/VIPG/releases), abrilo desde Descargas y elegí **Instalar o actualizar**. Al terminar, probá la voz.
- **Modo Juego.** Si ya tenés Decky Loader, podés probar el paquete ZIP de VisionDeck desde los ajustes de desarrollador de Decky. Abrí **… → Decky → VisionDeck** y elegí **Preparar VisionDeck**. La publicación en la tienda de Decky está pendiente.

La [guía de instalación](docs/INSTALLATION_STEAM_DECK.md) explica cómo usar el mando, habilitar los filtros en un juego y reportar fallos. Si probás esta alfa, contá qué juego usaste y qué paso te resultó difícil en el [registro de incidencias](https://github.com/Muscian/VIPG/issues).

## Arquitectura

```text
 Decky QAM ── puente Python ──┐
 CLI / otras interfaces ─────┴── HTTP + WebSocket / socket Unix
 RetroArch AI Service ────────── HTTP / 127.0.0.1:17865
                                      │
                               apps/daemon
                         perfil activo y lectura
                            /               \
           packages/core                   packages/ports
           perfiles, ROI, eventos           contratos tipados
                                                  │
                         ┌─────────────┬──────────┼───────────┐
                      vkBasalt      PipeWire   RapidOCR     Piper
                      RetroArch     grim/X11   ONNX CPU     espeak-ng
                         + contexto Gamescope, Steam Input y X11
```

El panel permite ajustar filtros durante la partida. La extensión incluida de vkBasalt lee uniforms compartidos por los tres shaders. El lector compara primero los píxeles de la región y luego el texto reconocido. Cada juego conserva sus excepciones sobre el perfil global.

| Componente | Entrada |
|---|---|
| Arquitectura, contratos y aceptación | [Especificaciones](specs/01-architecture.md) · [IPC](specs/02-ipc-protocol.md) · [Funciones](specs/03-accessibility-features.md) · [SteamOS](specs/04-steamos-constraints.md) |
| Modelos y perfiles | [Esquema JSON](specs/profile.schema.json) · [Sobreescrituras](specs/profile-override.schema.json) |
| Adaptadores y compilación | [Guía de extensión](docs/EXTENDING_FRAMEWORKS.md) |
| Pruebas realizadas y escenarios físicos pendientes | [Verificación](docs/INSTALLATION_STEAM_DECK.md#verificación) |

## Desarrollo

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/pytest -q
(cd adapters/ui-decky && npm ci && npm run build)
```

## Publicar una versión

La [guía de distribución](docs/DISTRIBUTION.md) cubre el instalador y el paquete de Decky. Los recorridos que hay que probar están en la [especificación de distribución](specs/05-distribution.md).

## Próximos pasos

- **Esta versión** incluye lectura manual y de subtítulos, perfiles por juego, tres shaders en caliente, CLI, plugin de Decky e integración con RetroArch.
- **Siguiente hito** es completar la matriz física en Steam Deck LCD/OLED con Vulkan nativo, DXVK, VKD3D y EmuDeck y publicar mediciones de latencia y batería.
- **Extensiones previstas** incluyen captura Wayland mediante portal con consentimiento, adaptador Windows/ReShade y motores OCR alternativos.

El código propio usa la licencia MIT. Las bibliotecas nativas derivadas, el código de Decky y los modelos conservan sus licencias de origen. [Licencia](LICENSE) · [Avisos de terceros](docs/THIRD_PARTY.md)
