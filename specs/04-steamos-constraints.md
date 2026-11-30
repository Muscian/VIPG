# SteamOS, aislamiento y rendimiento

La instalación reside en el home del usuario (habitualmente /home/deck), con configuración bajo ~/.config, aplicación y modelos bajo ~/.local/share y servicio systemd de usuario. El socket y archivos efímeros se guardan en el directorio de ejecución del usuario. El instalador no modifica /usr ni requiere desactivar steamos-readonly. Respeta instalaciones de Decky ajenas y perfiles al desinstalar.

La capa gráfica se activa por juego y debe coincidir con la arquitectura del proceso Vulkan. Steam Input puede mapear F8 en un botón trasero. Gamescope expone el AppID por Xwayland y un nodo de vídeo PipeWire cuando la sesión lo permite. Se puede proporcionar un nodo explícito. En escritorio se admiten grim o captura X11. Los errores se exponen en health y en la UI.

Se reutiliza el motor OCR y se limita su paralelismo. Un único ciclo continuo evita solapar OCR. Solo se guardan parámetros y perfiles; imágenes y texto reconocido permanecen en memoria. La capa no realiza I/O de archivos por píxel. La latencia real y el impacto en batería se miden en hardware con lectura automática encendida y apagada; no se asigna un presupuesto verificado sin medición. Para juegos con anti-cheat, consultar las condiciones del título y omitir la capa cuando corresponda.

El [flujo de distribución](05-distribution.md) documenta el instalador gráfico, el paquete de Decky y sus pruebas de aceptación.
