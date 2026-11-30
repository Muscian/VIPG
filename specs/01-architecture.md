# Arquitectura y contratos v1

Dependencias permitidas: Core → biblioteca estándar y Pydantic; Ports → Core; adaptadores → Ports/Core; Runtime → Ports/Core. La raíz de composición del daemon elige implementaciones. Las UIs son clientes IPC. El Core nunca importa Linux, Steam, HTTP, modelos neuronales ni dispositivos.

| Puerto | Contrato |
|---|---|
| IVisualPipelineAdapter | apply(VisualFilterConfig) materializa el estado visual completo |
| IScreenCaptureAdapter | capture(ScreenRegion) devuelve una imagen PIL RGB recortada; close libera el flujo |
| IOCREngineAdapter | recognize(imagen) devuelve líneas en orden de lectura |
| ITTSEngineAdapter | speak(texto, configuración, manual) encola; cancel/close interrumpen síntesis y audio |
| IControlUIAdapter | request(método, ruta, datos) transporta una operación de control |
| IGameContextAdapter | current devuelve steam-ID, exe-nombre o global; hotkey comprueba el flanco del atajo |

AccessibilityProfile contiene visual y reader. ScreenRegion expresa x,y,width,height normalizados, origen arriba a la izquierda, y exige un rectángulo contenido con área positiva. VisualFilterConfig incluye interruptor, contraste, saturación, bordes, inversión, corrección de color, hasta tres zonas y una lupa. ScreenReaderConfig contiene ROI, modo continuo, periodo, idioma y velocidad. La versión inicial es 1. Los esquemas JSON en este directorio son comprobables contra los modelos.

El estado efectivo se obtiene fusionando valores de fábrica, global.json y el parche del juego en ese orden. Objetos se fusionan por clave y listas se sustituyen completas. Cada archivo contiene sólo cambios explícitos y schema_version. Nunca se usan nombres de ruta arbitrarios. Un escritor único serializa cambios, valida los perfiles afectados antes de publicar y reemplaza archivos completos de forma atómica. El bus del Core emite cambios tras el guardado. Los consumidores lentos pueden resincronizarse consultando el estado.

El daemon mantiene la selección automática o explícita y coordina aplicación visual, captura, OCR, deduplicación y voz. La prioridad manual cancela la narración previa. Los resultados de una lectura antigua se descartan al cambiar de contexto. Los adaptadores costosos se inicializan bajo demanda.
