# Instalar VisionDeck en Steam Deck

VisionDeck es software abierto en alfa. La primera instalación necesita internet para descargar Python, los modelos de lectura y las voces.

## 1. Instalar VisionDeck

### Desde el modo Escritorio

1. En Steam, elegí **Encendido → Cambiar a escritorio**.
2. En [Releases](https://github.com/Muscian/VIPG/releases), descargá **Instalar-VisionDeck.desktop** cuando esté disponible. En **Descargas**, abrí el archivo y elegí **Instalar o actualizar**. Si Plasma pregunta si querés ejecutar el lanzador, revisá que provenga del release de VisionDeck y elegí **Ejecutar**.
3. Elegí **Probar voz** y escuchá el mensaje de prueba. Para usar el panel con el mando, instalá [Decky Loader](https://github.com/SteamDeckHomebrew/decky-loader#installation) si aún no lo tenés y agregá el complemento VisionDeck.

### Desde el modo Juego con Decky

El paquete de prueba se instala con **Install plugin from ZIP** en los ajustes de desarrollador de Decky. Una vez instalado, abrí **… → Decky → VisionDeck** y pulsá **Preparar VisionDeck**. Cuando termine, elegí **Probar voz**. El recorrido de búsqueda e instalación desde la tienda estará disponible si Decky acepta VisionDeck.

Los dos métodos conservan los perfiles cuando actualizás. Si la preparación falla, revisá la conexión o el espacio disponible y volvé a intentarlo.

## 2. Activar los filtros en un juego

```text
Biblioteca → Juego → ⚙ → Propiedades → General → Opciones de lanzamiento
```

```text
ENABLE_VKBASALT=1 "/home/deck/.local/share/visiondeck/launch" %command%
```

El lanzador selecciona la configuración de VisionDeck y desactiva la capa vkBasalt de sistema para ese proceso. En una instalación sin otro vkBasalt ni configuración previa, también funciona `ENABLE_VKBASALT=1 %command%`. Si ya hay opciones, conserva el comando del juego y usa una sola aparición de `%command%`. Para Proton usa su ruta Vulkan normal, DXVK para Direct3D 9–11 y VKD3D-Proton para Direct3D 12. Los filtros necesitan un proceso que presente con Vulkan.

**Anti-cheat.** Comprueba si el título permite capas de posprocesado antes de activarlas. Para jugar sin la capa, retira la opción de lanzamiento. El lector usa la captura que permita la sesión.

## 3. Ajustar el perfil con el mando

Abre **… → Decky → VisionDeck** con el juego en primer plano. Comprueba la línea **Perfil steam-…**. Con **Aplicar preset**, elige *Alto contraste*, *Lupa de subtítulos*, *Realce de bordes* o *Daltonismo*. Puedes elegir la corrección de protanopía, deuteranopía o tritanopía. Cada ajuste se guarda en el perfil mostrado.

![Diagrama de una pantalla con una región de subtítulos abajo y su lupa con borde arriba](regions.svg)

En **Regiones de pantalla**, selecciona **Subtítulos (OCR)** para editar el área que se reconoce o **Zona dinámica 1** para editar el primer filtro local. Los porcentajes parten de la esquina superior izquierda. Para mover una región que ocupa todo el ancho, reduce primero su ancho. La lupa tiene regiones de origen y destino independientes que también puedes ajustar desde la CLI.

**Leer región ahora** y **Leer pantalla completa** disparan OCR inmediato. Para leer con el menú cerrado, entra en **Juego → Mando → Editar diseño → Botones traseros**, asigna **Teclado → F8** a L4 o R4 y guarda el diseño. **Leer subtítulos automáticamente** muestrea la ROI cada 750 ms de forma predeterminada. Elige el idioma y la velocidad en el panel.

## 4. Controlar por terminal

```bash
VD="$HOME/.local/share/visiondeck/venv/bin/visiondeck"
"$VD" state
"$VD" context global
"$VD" patch '{"reader":{"language":"es","interval_ms":900}}'
"$VD" context auto
"$VD" read --full
"$VD" speak 'Prueba de voz'
"$VD" cancel
"$VD" preset magnifier
"$VD" patch '{"visual":{"magnifier":{"source":{"x":0.1,"y":0.72,"width":0.8,"height":0.2},"zoom":2.25}}}'
```

Para configurar un juego fuera de una sesión, usa `"$VD" context steam-123` o `"$VD" context exe-retroarch`, ajusta y vuelve a `"$VD" context auto`. El archivo de ese perfil aparece tras el primer cambio. Los tramos solapados de las zonas dan prioridad a la primera en la lista. La intensidad de los bordes admite 0–1 y el algoritmo admite `sobel` y `laplacian`.

## 5. EmuDeck y RetroArch

Para un emulador Vulkan independiente, aplica la opción de lanzamiento al acceso directo de Steam generado por Steam ROM Manager. Si prefieres el preset nativo de RetroArch, selecciona el controlador de vídeo **vulkan**, guarda y reinicia RetroArch. Genera la configuración adicional:

```bash
~/.local/share/visiondeck/emudeck
retroarch --appendconfig "$HOME/.config/visiondeck/retroarch.cfg"
```

Para RetroArch instalado por Flatpak:

```bash
flatpak run --filesystem="$HOME/.config/visiondeck:ro" \
  --filesystem="$HOME/.local/share/visiondeck/shaders:ro" \
  org.libretro.RetroArch --appendconfig "$HOME/.config/visiondeck/retroarch.cfg"
```

Añade `--appendconfig "/home/deck/.config/visiondeck/retroarch.cfg"` a los argumentos que ya usa tu lanzador de RetroArch, manteniendo sus rutas de core y ROM. El comando Flatpak necesita las dos rutas accesibles y acceso de red al loopback del host. También puedes cargar `visiondeck.slangp` desde **Menú rápido → Shaders → Cargar preset**. Bajo **Ajustes → Entrada → Teclas rápidas**, asigna **AI Service**; al pulsarlo el daemon recibe la imagen y la narra. Si también tienes activado el narrador propio de RetroArch, desactívalo para evitar oír el texto dos veces. El preset Slang ofrece contraste y bordes ajustables desde RetroArch. El panel de Decky controla la sesión vkBasalt.

## Solución de problemas

| Síntoma | Comprobación |
|---|---|
| El panel muestra un error de conexión | Ejecuta `systemctl --user restart visiondeck-daemon.service` y consulta `journalctl --user -u visiondeck-daemon.service -n 60`. |
| La pantalla se captura en negro | Consulta `visiondeck health` después de una lectura. En Game Mode debe indicar `pipewire`. Usa `pw-dump` para identificar el nodo de clase Video/Source de Gamescope. X11 puede mostrar únicamente ventanas Xwayland. |
| La sesión usa un nodo específico | En `~/.config/visiondeck/session.env` añade `VISIONDECK_PIPEWIRE_NODE=42` con el ID real. Reinicia el servicio. Vuelve a comprobar el ID al cambiar de sesión. |
| El escritorio Wayland no entrega imagen | El fallback grim necesita un compositor que exponga screencopy. En una sesión X11 se usa XCB. Para importar el entorno desde la sesión correcta usa `systemctl --user import-environment DISPLAY WAYLAND_DISPLAY XAUTHORITY` y reinicia el servicio. |
| F8 no dispara | Comprueba el diseño del mando del juego y el campo `input` en health. Con Xwayland, el proceso escucha F8 en los displays disponibles de Steam y del juego. Una sesión Wayland que reserve la tecla puede requerir el botón del panel. |
| El AppID es global | Revisa `xprop -root GAMESCOPE_FOCUSED_APP_GFX` en el display principal de Game Mode; la CLI permite seleccionar el AppID explícitamente. |
| Filtros ausentes | Verifica que el renderizador sea Vulkan, aplica un preset y reinicia el juego tras añadir las opciones de lanzamiento. Los cambios posteriores de parámetros se leen durante la partida. |
| OCR lento o se confunde con el fondo | Reduce la ROI al texto y aumenta el intervalo. La primera lectura carga los modelos. Letras estilizadas, contornos y texto animado afectan a la precisión. |
| No se oye voz | Ejecuta `visiondeck speak 'Prueba'`, consulta `tts_error` en health y comprueba el dispositivo de salida. Sin voz instalada se necesita `espeak-ng`. La reproducción usa `pw-play` o `aplay`. |
| El puerto 17865 está ocupado | Identifica el proceso con `ss -ltnp`. Libera el puerto o cierra la segunda instancia antes de reiniciar el servicio. |
| Falló una descarga | Repite el instalador con conexión. Los modelos que ya coinciden con su SHA-256 se reutilizan. |

## Verificación

La validación en Linux incluyó las pruebas de perfiles, deduplicación, IPC, eventos y prioridad manual. También se compiló la UI, se procesó texto mediante RapidOCR y se sintetizó WAV en ambos idiomas. Se probó la captura de una ROI de 80 × 60 sobre una fuente PipeWire de 160 × 120. Con Mesa lavapipe, Xvfb y un proceso Vulkan de 64 bits se cargaron los tres shaders y se comprobó el cambio de píxeles en caliente. La biblioteca i686 se compiló en modo cruzado. La instalación se ejercitó con directorios aislados y un sustituto del gestor de servicios; la unidad se comprobó con systemd-analyze. Al reinstalar y desinstalar se conservaron un perfil por AppID y la configuración de vkBasalt preexistente. En una prueba integral del endpoint de RetroArch, una imagen con «Continuar la misión» produjo ese texto y un WAV de 22.050 Hz. Las dos etapas del preset Slang también se compilaron y validaron como SPIR-V.

Para aceptar en hardware, abre un título Vulkan nativo, uno Proton/DXVK, uno Proton/VKD3D y una ROM de EmuDeck. En cada uno comprueba el AppID antes y después de abrir el QAM, modifica la lupa, usa F8 y prueba un cambio de subtítulos. Registra versión de SteamOS/Decky, arquitectura y backend de captura. Compara tiempos de frame y consumo con monitorización apagada y encendida en la misma escena. Queda pendiente esta validación física, incluida la reproducción por altavoces y la ejecución Vulkan de 32 bits.

## Desinstalar

```bash
./scripts/uninstall-steamos.sh
```

Se conservan los perfiles en `~/.config/visiondeck/profiles/`. Retira también la opción de lanzamiento de Steam y el argumento adicional de RetroArch de los accesos directos que configuraste. Si instalaste el plugin desde Decky y ese directorio lo gestiona Loader, elimínalo desde sus ajustes.

## Instalación desde el código fuente

Desde Steam, elige **Encendido → Cambiar a escritorio**. Abre la carpeta del repositorio en Dolphin, haz clic derecho y elige **Abrir terminal aquí**.

```bash
./scripts/install-steamos.sh
systemctl --user status visiondeck-daemon.service --no-pager
~/.local/share/visiondeck/venv/bin/visiondeck health
```

El script verifica las bibliotecas nativas, prepara Python 3.12 y el entorno virtual, instala RapidOCR y descarga el reconocedor latino y las voces española e inglesa. Los modelos llevan SHA-256 y las voces incluyen sus fichas. Si hay npm, compila el panel con el lockfile. En los demás casos instala el frontend ya compilado. Puedes repetir la instalación para actualizar conservando los perfiles.

| Ruta bajo tu directorio personal | Contenido |
|---|---|
| `.local/share/visiondeck/` | Entorno, modelos, shaders, lanzador y VisionDeck.zip |
| `.config/visiondeck/profiles/` | Excepciones globales y por juego |
| `.config/vkBasalt/visiondeck.conf` | Configuración de shaders propia |
| `.local/share/vulkan/implicit_layer.d/visiondeck-*.json` | Manifiestos de 32 y 64 bits |
| `.config/systemd/user/visiondeck-daemon.service` | Servicio de usuario |
| `homebrew/plugins/VisionDeck/` | Plugin de acceso rápido |

Si el instalador indica que Decky gestiona el directorio de plugins, activa su **Developer mode** y usa **Install plugin from ZIP** con `~/.local/share/visiondeck/VisionDeck.zip`. Regresa a Game Mode o recarga el plugin desde los ajustes de Decky.
