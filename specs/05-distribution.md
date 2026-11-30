# Distribución en Steam Deck

VisionDeck tiene dos entradas de instalación para SteamOS x86_64. Ambas preparan el mismo servicio, las mismas voces y las capas Vulkan de 32 y 64 bits en la cuenta del jugador. La primera instalación necesita internet. Los perfiles siguen en el directorio de configuración del usuario.

## Modo Escritorio

La descarga pública ofrece un lanzador **Instalar VisionDeck** que se abre desde Dolphin. El asistente pide confirmación, indica que la descarga puede tardar unos minutos y verifica el SHA-256 del paquete de esa versión antes de extraerlo. Tras iniciar el servicio, ofrece una prueba de voz y un enlace a la guía de uso. Si falla, muestra el registro y permite reintentar abriendo el mismo archivo. La instalación de Decky Loader se hace por separado.

## Modo Juego

Con Decky Loader instalado, el jugador abre VisionDeck desde el botón **…** y elige **Preparar VisionDeck**. El ZIP incluye los archivos del servicio y el instalador de usuario. El panel permite reintentar, probar la voz y consultar la opción de lanzamiento que corresponde a su cuenta. Cada juego activa su propia capa Vulkan tal como describe la [especificación de SteamOS](04-steamos-constraints.md).

El paquete de tienda vive en un árbol generado con los archivos que el compilador de Decky espera en la raíz. El código se mantiene en este repositorio. El submódulo del catálogo apunta a una revisión pública concreta del árbol generado.

## Aceptación

| Prueba | Resultado esperado |
|---|---|
| Instalación de Escritorio en una cuenta nueva | Desde Dolphin, confirmar la instalación y oír la prueba de voz sin abrir Konsole. Probar con texto ampliado en Plasma. |
| Instalación de Decky en modo Juego | Con Decky ya instalado, completar la preparación y probar la voz usando el mando. |
| Red desconectada y reconectada | Mostrar el error y el registro. Al recuperar internet, el mismo botón completa la preparación sin borrar perfiles. |
| Actualización desde una instalación anterior | Conservar perfiles y rutas del lanzador. La versión nueva queda registrada cuando el servicio responde. |
| Juego Vulkan | Agregar la opción indicada al juego, volver a iniciarlo y comprobar que se aplica un preset desde el panel. |
| Revisión de Decky | Reproducir el recorrido en SteamOS Preview por las bibliotecas nativas dinámicas. Registrar también pruebas propias en Stable y Beta. |
