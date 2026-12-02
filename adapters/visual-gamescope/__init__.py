"""Select a renderer and apply VisionDeck effects to the game surface in Gamescope."""

import os
import socket
import time
from contextlib import suppress
from pathlib import Path

from Xlib import Xatom
from vd_gamescope.gamescope import X_ERRORS, Gamescope, visiondeck_layer_loaded
from vd_visual import VkBasalt
from vd_visual.uniforms import UNIFORM_NAMES, uniform_vectors
from visiondeck_core import ScreenRegion, VisualFilterConfig
from visiondeck_core.models import FullscreenMagnifier
from visiondeck_core.state import atomic_write

from .wayland import TIMEOUT, ReShadeConnection, display_candidates, peer_credentials

EFFECT = "VisionDeck/VisionDeckGame.fx"
EFFECT_PROPERTY = "GAMESCOPE_RESHADE_EFFECT"
TECHNIQUE_PROPERTY = "GAMESCOPE_RESHADE_TECHNIQUE_IDX"
SHADER_FILES = (
    "VisionDeckGame.fx", "VisionDeck.fxh", "VisionDeck_Regional.fxh",
    "VisionDeck_SmartContrastAndEdges.fx", "VisionDeck_DynamicZones.fx", "VisionDeck_MagnifierPiP.fx",
)
GRAPHICS_ERRORS = (OSError, *X_ERRORS)


def install_shaders(shaders: Path, home: Path) -> None:
    directory = home / ".local/share/gamescope/reshade/Shaders" / Path(EFFECT).parent
    for filename in SHADER_FILES:
        atomic_write(directory / filename, (shaders / filename).read_bytes())


def clear_effect(game: Gamescope) -> None:
    if game.property(EFFECT_PROPERTY) == EFFECT.encode("ascii"):
        game.root.delete_property(game.atom(EFFECT_PROPERTY))
        game.connection.sync()


def clear_stale_effect() -> None:
    game = Gamescope.connect()
    if game is not None:
        try:
            clear_effect(game)
        finally:
            game.close()


def open_reshade(game: Gamescope, runtime_dir: Path) -> ReShadeConnection:
    # The X11 listening socket may belong to Xwayland or to the process
    # that created it and passed it to Xwayland. Match the Wayland peer.
    peers: set[int] = set()
    with suppress(OSError, ValueError, IndexError):
        with socket.fromfd(game.connection.fileno(), socket.AF_UNIX, socket.SOCK_STREAM) as x11:
            x_pid, _, _ = peer_credentials(x11)
        peers.add(x_pid)
        stat = Path(f"/proc/{x_pid}/stat").read_text()
        peers.add(int(stat.rsplit(")", 1)[1].split()[1]))

    candidates: list[socket.socket] = []
    try:
        for path in display_candidates(runtime_dir):
            connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                connection.settimeout(TIMEOUT)
                connection.connect(str(path))
                pid, uid, _ = peer_credentials(connection)
            except OSError:
                connection.close()
                continue
            if uid != os.getuid():
                connection.close()
                continue
            candidates.append(connection)
            if pid in peers:
                link = ReShadeConnection(connection)
                candidates.pop()
                return link

        # Some launchers put the X11 socket behind a different process. The
        # fallback still requires a same-user server exposing the protocol.
        if len(candidates) == 1:
            link = ReShadeConnection(candidates[0])
            candidates.pop()
            return link
        if candidates:
            raise OSError("Could not identify which Gamescope session is active.")
    finally:
        for connection in candidates:
            connection.close()
    raise OSError("The active Gamescope Wayland socket was not found.")


class Compositor:
    def __init__(self, runtime_dir: Path) -> None:
        self.runtime_dir = runtime_dir
        self.game: Gamescope | None = None
        self.link: ReShadeConnection | None = None
        self.next_probe = 0.0
        self.next_link_probe = 0.0
        self.active = False
        self.previous_technique: int | None = None
        self.vectors: tuple[bytes, ...] = ()
        self.detail = ""

    def route(self, key: str) -> str:
        now = time.monotonic()
        if self.game is None and now >= self.next_probe:
            self.game = Gamescope.connect()
            self.next_probe = now + 2
        game = self.game
        if game is None:
            self.detail = "The Gamescope session was not found."
            return "unavailable"
        app, _ = game.focus()
        if not app or key != f"steam-{app}":
            self.detail = "Waiting for the focused game's profile." if app else "Gamescope has no focused game."
            return "unavailable"
        pid = game.game_owner(game.game_display())
        # Only the Vulkan fallback needs to identify the game's process.
        with suppress(OSError):
            if pid is not None and visiondeck_layer_loaded(pid):
                self.detail = ""
                return "vkbasalt"
        path = game.property(EFFECT_PROPERTY)
        if path and path != EFFECT.encode("ascii"):
            self.detail = "Gamescope is already using another ReShade effect."
            return "unavailable"
        if self.active and not path:
            self.active = False
            self.vectors = ()
        if self.link is not None and not self.link.alive():
            self.disable()
            self.close_link()
        if self.link is None:
            if now < self.next_link_probe:
                return "unavailable"
            self.next_link_probe = now + 2
            try:
                if not game.connection.intern_atom(EFFECT_PROPERTY, only_if_exists=True):
                    raise OSError("This Gamescope version cannot apply a ReShade effect.")
                self.link = open_reshade(game, self.runtime_dir)
            except OSError as exc:
                self.detail = str(exc)
                return "unavailable"
        self.detail = ""
        return "gamescope"

    def apply(self, vectors: tuple[bytes, ...]) -> None:
        if self.game is None or self.link is None:
            raise OSError("The Gamescope renderer disconnected.")
        game, link = self.game, self.link
        if not self.active:
            path = game.property(EFFECT_PROPERTY)
            if path and path != EFFECT.encode("ascii"):
                raise OSError("Gamescope is already using another ReShade effect.")
        updates = [
            (name, value) for i, (name, value) in enumerate(zip(UNIFORM_NAMES, vectors, strict=True))
            if not self.vectors or self.vectors[i] != value
        ]
        if updates:
            link.set_uniforms(updates)
        if not self.active:
            link.synchronize()
            self.previous_technique = game.property(TECHNIQUE_PROPERTY)
            game.root.change_property(game.atom(TECHNIQUE_PROPERTY), Xatom.CARDINAL, 32, [0])
            game.root.change_property(game.atom(EFFECT_PROPERTY), game.atom("UTF8_STRING"), 8, EFFECT.encode("ascii"))
            self.active = True
            game.connection.sync()
        self.vectors = vectors

    def disable(self) -> None:
        if not self.active or self.game is None:
            return
        self.active = False
        self.vectors = ()
        game = self.game
        if game.property(EFFECT_PROPERTY) != EFFECT.encode("ascii"):
            return
        if game.property(TECHNIQUE_PROPERTY) == 0:
            atom = game.atom(TECHNIQUE_PROPERTY)
            if self.previous_technique is None:
                game.root.delete_property(atom)
            else:
                game.root.change_property(atom, Xatom.CARDINAL, 32, [self.previous_technique])
        clear_effect(game)

    def close_link(self) -> None:
        self.vectors = ()
        if self.link is not None:
            self.link.close()
            self.link = None

    def close(self) -> None:
        with suppress(*GRAPHICS_ERRORS):
            self.disable()
        self.close_link()
        if self.game is not None:
            with suppress(*GRAPHICS_ERRORS):
                self.game.close()
            self.game = None
        self.active = False
        self.next_link_probe = 0.0


def needs_effect(config: VisualFilterConfig) -> bool:
    return config.enabled and bool(
        config.contrast != 1 or config.saturation != 1 or config.invert or config.edges
        or config.color != "none" or config.outside_dim or config.zones or config.magnifier.enabled
        or any(entry.enabled for entry in config.filters)
    )


class VisualRouter:
    def __init__(self, vkbasalt: VkBasalt, compositor: Compositor) -> None:
        self.vkbasalt, self.compositor = vkbasalt, compositor
        self.backend = "unavailable"
        self.key = "global"
        self.config = VisualFilterConfig()
        self.fullscreen: FullscreenMagnifier | None = None
        self.selection: ScreenRegion | None = None
        self.vulkan_neutral = False

    @property
    def detail(self) -> str:
        return self.compositor.detail

    def set_context(self, key: str) -> None:
        if key != self.key:
            self.key = key
            try:
                self.compositor.disable()
            except GRAPHICS_ERRORS:
                self.compositor.close()
            self.backend = "unavailable"

    def refresh(self) -> None:
        try:
            backend = self.compositor.route(self.key)
            if backend == self.backend:
                # A compositor connection can recover while the game stays focused.
                if backend == "gamescope" and not self.compositor.active:
                    self._apply()
                return
            previous = self.backend
            self.backend = backend
            if backend != "gamescope":
                self.compositor.disable()
            if backend == "gamescope" or previous == "gamescope":
                self._apply()
        except GRAPHICS_ERRORS as exc:
            self._recover(exc)

    def _recover(self, exc: Exception) -> None:
        self.compositor.close()
        self.compositor.detail = str(exc)
        self.backend = "unavailable"
        if self.vulkan_neutral:
            with suppress(OSError):
                self._apply()

    def _apply(self) -> None:
        if self.backend == "gamescope":
            # Keep the other output neutral even if a game loads the Vulkan layer late.
            if not self.vulkan_neutral:
                self.vkbasalt.apply(VisualFilterConfig())
                self.vulkan_neutral = True
            if self.selection is not None or self.fullscreen is not None or needs_effect(self.config):
                self.compositor.apply(uniform_vectors(
                    self.config, fullscreen=self.fullscreen, selection=self.selection,
                ))
            else:
                self.compositor.disable()
        else:
            self.vkbasalt.apply(self.config, fullscreen=self.fullscreen, selection=self.selection)
            self.vulkan_neutral = False

    def apply(
        self, config: VisualFilterConfig, *, fullscreen: FullscreenMagnifier | None = None,
        selection: ScreenRegion | None = None,
    ) -> None:
        self.config, self.fullscreen, self.selection = config, fullscreen, selection
        try:
            self._apply()
        except GRAPHICS_ERRORS as exc:
            self.fullscreen = self.selection = None
            self._recover(exc)
            raise OSError(str(exc)) from exc

    def close(self) -> None:
        self.compositor.close()
