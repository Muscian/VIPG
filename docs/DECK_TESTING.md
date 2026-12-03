# Iterar en la Steam Deck con Codex

Usá la Deck física para validar el camino real de VisionDeck por Gamescope, PipeWire y la GPU. Valve admite una Deck comercial como devkit y recomienda la virtualización principalmente para probar la interfaz. [FAQ de Steamworks](https://partner.steamgames.com/doc/steamhardware/steamdeck/faq)

## Conexión inicial

La ruta más corta es ejecutar Codex CLI en una computadora de la misma red que la Deck. En Modo Escritorio, abrí Konsole, configurá una contraseña con `passwd` si aún no tenés una y ejecutá `sudo systemctl start sshd`. Desde la computadora de desarrollo, verificá la huella SSH con la que muestra `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` en la Deck e instalá tu clave pública con `ssh-copy-id deck@IP_DE_LA_DECK`. Volvé a Modo Juego. El servicio iniciado con `start` puede requerir otro inicio después de reiniciar.

Para Codex Cloud, el propio entorno que ejecuta el agente necesita una ruta privada hacia la Deck (por ejemplo, una VPN entre ambos), una identidad SSH autorizada y la huella verificada en ese entorno. Una dirección de la LAN de tu casa sólo sirve si ese entorno puede alcanzarla. La herramienta acepta cualquier alias de OpenSSH, incluyendo uno configurado con ProxyJump. Probá desde la terminal donde corre el agente:

```bash
ssh -o BatchMode=yes deck@IP_DE_LA_DECK 'id -un; systemctl --user is-system-running'
```

## Ciclo del agente

Desde el repositorio, con el juego cerrado para la instalación inicial:

```bash
deck=deck@IP_DE_LA_DECK
scripts/deck-test "$deck" deploy
scripts/deck-test "$deck" status
```

`deploy` envía el commit local de HEAD y ejecuta el instalador del runtime del proyecto. Actualiza los servicios de usuario, el panel nativo, los shaders y los componentes del runtime de la Deck. La primera instalación descarga dependencias y voces. Los cambios del frontend de Decky requieren su propio paquete. Usá un commit por iteración y guardá la evidencia fuera del árbol de trabajo.

Abrí un juego en Modo Juego y dejalo en una pantalla estática, a pantalla completa, con detalles distinguibles en el centro y los bordes. Cerrá el panel y cualquier superposición. El comando de estado debe indicar el contexto steam del juego y el backend gamescope o vkbasalt. Con esa escena, el agente puede repetir:

```bash
artifacts=$(mktemp -d)
scripts/deck-test "$deck" frame > "$artifacts/live.png"
scripts/deck-test "$deck" verify-zoom > "$artifacts/zoom.zip"
unzip -p "$artifacts/zoom.zip" result.json
```

La prueba exige la revisión instalada, toma una imagen, pide zoom 2× centrado por el WebSocket del daemon, vuelve a 1× y toma la imagen restaurada. Compara el fotograma ampliado con el recorte central esperado y comprueba que el último se parezca al primero. Guarda los PNG disponibles y el resultado, incluso si falla una aserción. Un fallo de SSH o de arranque del intérprete puede dejar el archivo vacío. El código de salida de `verify-zoom` es el resultado para CI. La selección de una escena estática evita que una animación se confunda con el cambio visual. El cierre del WebSocket libera la lupa temporal si la prueba se interrumpe.

Para inspeccionar eventos en vivo, ejecutá `scripts/deck-test "$deck" events` en otra terminal. Para interactuar, `control` pasa argumentos al CLI instalado. Por ejemplo, `scripts/deck-test "$deck" control read --full` inicia la lectura de pantalla real y `scripts/deck-test "$deck" control cancel` la cancela. Consultá `control --help` para los comandos de perfiles, que pueden guardar cambios. Ejecutá una sola iteración por Deck a la vez. La captura verifica la imagen del nodo Gamescope y el control usa el IPC de VisionDeck. La pulsación física de los botones y la salida del panel LCD/OLED requieren observación independiente.

Después de actualizar la capa Vulkan o el lanzador, reiniciá el juego para que cargue la versión desplegada. Para volver a una versión anterior del runtime, desplegá desde un checkout limpio del commit deseado.
