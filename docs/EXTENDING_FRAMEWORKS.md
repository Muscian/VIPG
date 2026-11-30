# Añadir un adaptador

El Core conserva el perfil y sus reglas. El runtime trabaja contra los Protocol de `visiondeck_ports`. Cada implementación concreta se elige en `apps/daemon/server.py` mediante `compose()`. Un despliegue alternativo puede construir su propio Runtime con las mismas interfaces.

## OCR alternativo con Tesseract

Crea un paquete en `adapters/ocr-tesseract` y registra su nombre importable en `tool.setuptools.package-dir` y en `packages`. Este adaptador usa el ejecutable Tesseract con los diccionarios español e inglés instalados en el entorno correspondiente.

```python
import io
import subprocess
from PIL import Image

class TesseractOCR:
    def recognize(self, image: Image.Image) -> str:
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "spa+eng"],
            input=buf.getvalue(), capture_output=True, check=True, timeout=10,
        )
        return result.stdout.decode("utf-8").strip()
```

Importa `TesseractOCR` en la raíz de composición y pasa `TesseractOCR()` como parámetro `ocr` de Runtime. El orquestador llama a `recognize` en un hilo de trabajo y mantiene la deduplicación, la cola de voz y los errores de IPC. El adaptador debe devolver una cadena vacía cuando la imagen carezca de texto.

## Otra UI por IPC

Este cliente de escritorio usa el mismo protocolo que Decky. Obtiene la identidad del perfil antes de enviar la modificación para que un cambio de juego concurrente genere 409.

```python
import asyncio
from visiondeck_daemon.cli import Client

async def set_zoom() -> None:
    client = Client()
    state = await client.request("GET", "/v1/state")
    await client.request("PATCH", "/v1/profile", {
        "key": state["key"],
        "patch": {"visual": {"enabled": True, "magnifier": {"enabled": True, "zoom": 2.0}}},
    })

asyncio.run(set_zoom())
```

Una UI con WebSocket recibe el estado inicial y los cambios por `/v1/events`. Tras una desconexión, abre otro socket o consulta `/v1/state`. Una UI escrita en otro lenguaje sólo necesita HTTP sobre Unix. Para cambiar ese transporte, expón una interfaz local con control de acceso equivalente y conserva el contrato de operaciones.

## Otro backend gráfico

Implementa `apply(config: VisualFilterConfig) -> None`. Las coordenadas son fracciones del framebuffer y el origen está arriba a la izquierda. Una zona combina su rectángulo, contraste, saturación e inversión. Los campos `magnifier.source` y `destination` definen geometría independiente. Al desactivar el maestro, el renderizador debe devolver la imagen original.

Para Windows/ReShade puedes implementar un add-on que reciba el estado por una named pipe del usuario y actualice los uniforms de los efectos mediante la API de ReShade. El host Windows debe proporcionar su propia captura, detección del proceso y transporte. Los perfiles y las pruebas del Core son reutilizables. El adapter de vkBasalt sirve como ejemplo de traducción completa del modelo al shader.

### ABI de uniforms de vkBasalt

El daemon reemplaza `visiondeck.bin` atómicamente. Tiene exactamente doce vectores float4 IEEE-754 little-endian. La capa consulta un snapshot completo cada 50 ms como máximo por hilo, y copia el vector solicitado al uniform de vkBasalt. Un archivo ausente antes de la primera lectura deja el maestro apagado.

| Slot | Contenido en orden x, y, z, w |
|---|---|
| 0 | maestro, contraste, saturación, inversión |
| 1 | intensidad de bordes, kernel (0 Sobel, 1 Laplaciano), color (0–3), oscurecimiento exterior |
| 2 | cantidad de zonas, lupa activa, zoom, reservado |
| 3–4 | rectángulo fuente y rectángulo destino |
| 5–10 | por zona, rectángulo seguido de contraste, saturación, inversión, reservado |
| 11 | reservado |

La versión de vkBasalt está fijada por commit en `scripts/build-native.sh`. La extensión consiste en `live.patch` y `live_uniform.hpp`. Las bibliotecas incluidas se construyeron con GCC 10 sobre Debian bullseye, headers Vulkan y SPIR-V de bookworm y libstdc++ enlazada estáticamente. El capturador enlaza GStreamer 1.x y solicita buffers BGRx/BGRA/RGBx/RGBA. El proceso Python recibe sólo los píxeles de la ROI.

Para reconstruir en un SDK Linux x86_64 multilib, prepara g++, Meson, Ninja, pkg-config, glslangValidator, headers de Vulkan y SPIR-V, X11 de ambas arquitecturas y desarrollo de GStreamer app/video. Ejecuta desde la raíz:

```bash
./scripts/build-native.sh "$PWD/build/native"
file build/native/{x86_64,i686}/libvisiondeck_vkbasalt.so
```

El SDK necesita cabeceras visibles también para la compilación cruzada. `PKG_CONFIG_LIBDIR_I686` permite elegir el directorio de metadatos de X11 de 32 bits. El directorio de salida queda separado de los binarios distribuidos. Al actualizar esos binarios, regenera `scripts/native.sha256` y repite la prueba visual de cambios en caliente.

## Verificar un adaptador

Prueba primero el contrato aislado y luego sustitúyelo en `Runtime` mediante inyección. Las pruebas de `tests/test_runtime.py` muestran la captura, OCR y voz con dobles y prueban los endpoints HTTP y WebSocket reales. Para un capturador verifica esquinas, ROIs de un píxel, cambio de resolución y liberación del stream al apagar el modo continuo. En voz verifica además que una petición manual cancele la síntesis y el audio en curso.
