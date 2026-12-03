# Conectar Codex Cloud con la Steam Deck de VisionDeck

La Deck y el proxy administrado de Codex se unen a la misma red privada de Tailscale (tailnet). OpenSSH llega al puerto 22 de la Deck a través de HTTP CONNECT del proxy. Tailscale SSH autoriza al nodo de Codex a entrar como el usuario local `deck`. El agente verifica la clave pública del servidor en cada conexión. La Deck puede estar detrás de NAT y cambiar de Wi-Fi. Debe estar encendida, conectada y despierta durante las pruebas.

## 1. Preparar la política de Tailscale

Como administrador de la tailnet, agregá estas entradas a las secciones correspondientes de **Access controls**. Conservá las demás reglas que necesites. Los permisos son aditivos: revisá cualquier regla existente que otorgue acceso más amplio a los nodos etiquetados. La etiqueta de la Deck se asigna al dispositivo y puede cambiar los permisos que antes heredaba de tu usuario. [Reglas de Tailscale SSH](https://tailscale.com/docs/features/tailscale-ssh)

```json
{
  "tagOwners": {
    "tag:visiondeck-cloud": ["autogroup:admin"],
    "tag:visiondeck-deck": ["autogroup:admin"]
  },
  "grants": [
    {"src": ["tag:visiondeck-cloud"], "dst": ["tag:visiondeck-deck"], "ip": ["tcp:22"]}
  ],
  "ssh": [
    {"action": "accept", "src": ["tag:visiondeck-cloud"], "dst": ["tag:visiondeck-deck"], "users": ["deck"]}
  ]
}
```

## 2. En la Deck, una vez

En **Modo Escritorio → Konsole**, como usuario `deck`, configurá tu contraseña local con `passwd` si todavía la necesitás para usar sudo. Si Tailscale ya está instalado y conectado, saltá la instalación y usá `sudo /opt/tailscale/tailscale set --ssh --advertise-tags=tag:visiondeck-deck` (conservá en la lista cualquier otra etiqueta que necesites).

Para una instalación nueva:

```bash
git clone https://github.com/tailscale-dev/deck-tailscale.git ~/deck-tailscale
(cd ~/deck-tailscale && sudo bash tailscale.sh)
sudo /opt/tailscale/tailscale up --qr --ssh --advertise-tags=tag:visiondeck-deck
```

Escaneá el QR e iniciá sesión con una cuenta autorizada para asignar la etiqueta. Si tu tailnet exige aprobación de dispositivos, aprobá la Deck en **Machines**. Verificá que aparezca con `tag:visiondeck-deck`. El instalador de SteamOS habilita el servicio al arrancar. [Instalador para Steam Deck](https://github.com/tailscale-dev/deck-tailscale)

Obtené los dos valores públicos para Codex desde esa misma Konsole:

```bash
git clone https://github.com/Muscian/VIPG.git ~/VIPG
bash ~/VIPG/scripts/deck-cloud-info
```

Si ya tenés el repo, usá un checkout actualizado de `main`. El script requiere `jq` (también utilizado por el instalador de Tailscale). Si el servicio restringe la lectura del mapa, ejecutá `sudo bash ~/VIPG/scripts/deck-cloud-info`. Si aún falta la clave, verificá el estado de `tailscaled`, que SSH esté habilitado y que las etiquetas se hayan aplicado. Copiá sólo la IP y la clave pública Ed25519 que imprime el script. Volvé a Modo Juego.

## 3. Configuración reutilizable de Codex Cloud

En **Settings → Codex Cloud → Environments**, editá la configuración que usarás con VisionDeck. Los campos siguientes describen el entorno completo para las pruebas Python y el acceso a la Deck:

| Campo | Valor |
|---|---|
| Repositorio | `Muscian/VIPG`, rama base `main` |
| Imagen y herramientas | Linux con Bash, Git, cliente OpenSSH con `ProxyUseFdpass`, Python 3.11+ con `venv` y pip. Para la prueba local de dibujo X11, instalá también `xvfb` y sus dependencias en la imagen. |
| Script de inicialización | Desde la raíz del checkout: `bash scripts/setup-codex-cloud.sh`. Si el entorno arranca en /workspace: `cd /workspace/VIPG && bash scripts/setup-codex-cloud.sh`. Es repetible e instala el proyecto con sus dependencias de test y distribución en `.venv`. |
| Acceso HTTPS durante setup | Repositorio y registro Python configurado con sus hosts de descarga (con PyPI, `pypi.org` y `files.pythonhosted.org`). |
| Red privada / Tailscale | En la integración de VPN del entorno, cargá una **auth key de Tailscale** emitida para `tag:visiondeck-cloud`. Para varias instancias, generala reutilizable y efímera, con vencimiento y preaprobación si tu política lo permite. Guardala sólo en el campo de credenciales de la integración. |
| Acceso TCP | Con acceso Tailscale automático, alcanza con la política de la tailnet. Si la configuración requiere una lista de destinos TCP, agregá la IPv4 de la Deck como CIDR `/32`. |
| Variables de ejecución | `VISIONDECK_TS_IP` = IP impresa en la Deck. `VISIONDECK_TS_HOST_KEY` = valor completo `ssh-ed25519 AAAA…`, incluyendo el espacio, sin comillas. |
| Instrucciones del agente | El checkout incluye `AGENTS.md`. Para un campo de instrucciones de entorno podés copiar el bloque de abajo. |

```text
Trabajá desde el checkout de Muscian/VIPG y seguí AGENTS.md.
Para pruebas locales ejecutá .venv/bin/python -m pytest -q.
Para pruebas físicas empezá con scripts/deck-test cloud-deck doctor.
Usá el ejecutor exterior autorizado para conexiones al proxy TCP de Cloud.
Seguí docs/DECK_TESTING.md para deploy, control y evidencia.
Informá el commit probado y distinguí las pruebas locales de las físicas.
```

Guardá y **publicá** la configuración. Iniciá una tarea nueva desde esa versión para obtener un proxy recién inscrito y las variables actualizadas. La Deck necesita salida HTTPS para la primera instalación del runtime (dependencias, herramientas y modelos). Para reconstruir también el frontend de Decky, usá Node.js 24 y npm como en el flujo de distribución del repo. Si se modifica la clave de inscripción, renová la inscripción publicando y usando una instancia nueva. El cliente VPN corre en el proxy de Cloud. La imagen de trabajo sólo ejecuta el cliente SSH y Python estándar. [Auth keys de Tailscale](https://tailscale.com/docs/features/access-control/auth-keys)

## 4. Aceptación desde una tarea nueva

En el checkout, ejecutá los siguientes pasos. Las llamadas `cloud-deck` usan el proxy privado `proxy:8088` desde el ejecutor exterior autorizado. Si la herramienta requiere aprobación de ejecución exterior, solicitá esa aprobación para el comando de prueba correspondiente. El primer diagnóstico comprueba el sistema operativo, el usuario y la sesión de systemd, incluso antes de instalar VisionDeck.

```bash
.venv/bin/python -m pytest -q
scripts/deck-test cloud-deck doctor
scripts/deck-test cloud-deck deploy
scripts/deck-test cloud-deck status
```

Para verificar la imagen, dejá un juego enfocado en una escena estática. Conservá el código de salida de la verificación y el ZIP con las capturas. La guía de hardware explica qué se compara y los controles disponibles. [Pruebas en la Deck](DECK_TESTING.md)

```bash
artifacts=$(mktemp -d)
scripts/deck-test cloud-deck verify-zoom > "$artifacts/zoom.zip"
```

## Diagnóstico y baja

| Síntoma | Comprobación |
|---|---|
| Falta la IP o la clave | Verificá las variables de **ejecución** en la instancia publicada. |
| No se resuelve `proxy` o no conecta a 8088 | Comprobá el ejecutor exterior y que la integración Tailscale esté disponible y publicada. |
| HTTP 403 o 503 del proxy | Revisá la inscripción del proxy, los permisos TCP para esa IP y la vigencia de la auth key para nuevas instancias. |
| Timeout o acceso SSH denegado | Comprobá que la Deck esté despierta, ambos nodos estén en línea, las dos etiquetas coincidan y existan tanto la regla TCP como la regla SSH para `deck`. |
| Clave SSH distinta | Volvé a obtener la clave en la Konsole física y verificá el cambio de dispositivo o la reinstalación antes de actualizar la configuración. |
| `doctor` pasa y `status` falla | Ejecutá `deploy` y revisá el servicio de usuario de VisionDeck. El transporte ya llegó a SteamOS. |

Para retirar el acceso de inmediato, quitá la regla SSH y el permiso TCP de esta integración, y deshabilitá Tailscale SSH en la Deck con `sudo /opt/tailscale/tailscale set --ssh=false`. Revocá la auth key y retirá los nodos Cloud existentes en Machines. Revocar la clave impide nuevas inscripciones, pero los nodos ya inscritos conservan su identidad hasta su retirada o expiración.
