# Preparar una versión de VisionDeck

Desde la raíz del repositorio, con Python 3.12 y Node.js instalados:

```bash
python3 scripts/package-distribution.py build/distribution
```

El comando requiere un directorio de salida que aún no exista. El directorio `release` contiene tres archivos.

| Archivo | Uso |
|---|---|
| `Instalar-VisionDeck.desktop` | Descarga para el jugador en modo Escritorio |
| `VisionDeck-SteamOS.tar.gz` | Paquete que el lanzador descarga y verifica |
| `VisionDeck-Decky.zip` | Instalación de prueba desde Decky con **Install plugin from ZIP** |

Para publicar, subí los tres archivos como adjuntos de la misma release. La etiqueta debe coincidir con `adapters/ui-decky/package.json` y llevar el prefijo `v`. Para esta primera alfa, la etiqueta es `v0.2.0-alpha.1`. Marcala como pre-release. Los dos primeros adjuntos deben mantener su nombre, porque el lanzador verifica una URL y un hash específicos.

Para probar el instalador antes de publicar, copiá el lanzador y el archivo tar de la misma compilación a la carpeta **Descargas** de la Deck. Al abrir el lanzador, toma el archivo local si coincide su SHA-256.

## Catálogo de Decky

El árbol generado en `decky-source` contiene los manifiestos, el código del panel, la licencia y el paquete del servicio. Publicalo en una rama de distribución y usá su commit público como el submódulo `plugins/VisionDeck` del catálogo. Para una nueva versión, volvé a generar el árbol después de actualizar la versión de Python y la de npm.

La [plantilla de altas](https://github.com/SteamDeckHomebrew/decky-plugin-database/blob/main/.github/PULL_REQUEST_TEMPLATE/plugin_addition.md) pide indicar cuáles de las dependencias son nativas, verificar el funcionamiento en Stable y Beta, y reservar el casillero de Preview para el informe de un tercero. Los binarios de Vulkan y captura de VisionDeck están enlazados dinámicamente. El [README del complemento](DECKY.md) incluye el recorrido de prueba para quienes revisen el PR.

Para retirar el complemento, usá los ajustes de Decky. Si además querés retirar el servicio instalado en tu cuenta, ejecutá `scripts/uninstall-steamos.sh` desde el código fuente. Los perfiles se conservan.
