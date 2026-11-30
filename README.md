# VisionDeck

VisionDeck ayuda a jugadores con baja visión a ampliar una parte del juego, distinguir bordes y escuchar texto en pantalla. Su primera plataforma es Steam Deck. El OCR y la síntesis de voz funcionan en el dispositivo después de instalar los modelos.

## Inicio rápido en Steam Deck

En Modo Escritorio, abre Konsole en la raíz de esta copia del repositorio y ejecuta:

```bash
./scripts/install-steamos.sh
~/.local/share/visiondeck/venv/bin/visiondeck health
```

En las propiedades del juego, pega esta línea en **Opciones de lanzamiento**. El instalador imprime la ruta correspondiente si usas otra cuenta.

```text
ENABLE_VKBASALT=1 "/home/deck/.local/share/visiondeck/launch" %command%
```

Abre **… → Decky → VisionDeck**, selecciona **Alto contraste** y pulsa **Leer región ahora**. Asigna F8 a un botón trasero desde Steam Input para leer con el menú cerrado. El perfil inicial tiene los filtros y la lectura continua apagados.

[Instalación, diagramas, EmuDeck y solución de problemas](docs/INSTALLATION_STEAM_DECK.md)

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

## Roadmap

- **Esta versión** incluye lectura manual y de subtítulos, perfiles por juego, tres shaders en caliente, CLI, plugin de Decky e integración con RetroArch.
- **Siguiente hito** es completar la matriz física en Steam Deck LCD/OLED con Vulkan nativo, DXVK, VKD3D y EmuDeck y publicar mediciones de latencia y batería.
- **Extensiones previstas** incluyen captura Wayland mediante portal con consentimiento, adaptador Windows/ReShade y motores OCR alternativos.

El código propio usa la licencia MIT. Las bibliotecas nativas derivadas, el código de Decky y los modelos conservan sus licencias de origen. [Licencia](LICENSE) · [Avisos de terceros](docs/THIRD_PARTY.md)
