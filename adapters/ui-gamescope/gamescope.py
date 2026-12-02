"""Gamescope's interactive overlay and the game's Xwayland pointer."""

import os
import re
from contextlib import suppress
from pathlib import Path

from PIL import Image
from Xlib import X, Xatom, Xutil, display, error
from Xlib.ext import res, shape


X_ERRORS = (error.DisplayError, error.XError, error.ConnectionClosedError)
PANEL_APP_ID = 0x56444B  # VisionDeck's overlay identity, separate from the base game.
FOCUS_PROPERTIES = (
    "GAMESCOPE_FOCUSED_APP", "GAMESCOPE_FOCUSED_APP_GFX",
    "GAMESCOPE_FOCUS_DISPLAY", "GAMESCOPE_MOUSE_FOCUS_DISPLAY",
)


def local_display(name: str) -> str | None:
    match = re.fullmatch(r":([0-9]+)(?:\.0)?", name)
    return f":{match[1]}" if match else None


class Gamescope:
    def __init__(self, connection: display.Display) -> None:
        self.connection = connection
        self.root = connection.screen().root
        self.atoms: dict[str, int] = {}
        self.window = None
        self.colormap = None
        self.passive = False

    @classmethod
    def connect(cls) -> "Gamescope | None":
        candidates = [os.environ.get("DISPLAY", "")]
        candidates += [":" + path.name[1:] for path in Path("/tmp/.X11-unix").glob("X*")]
        for name in dict.fromkeys(map(local_display, candidates)):
            if name is None:
                continue
            try:
                connection = display.Display(name)
            except (OSError, *X_ERRORS):
                continue
            session = cls(connection)
            try:
                # Both properties are published on the main server in Steam mode.
                # The AppID property can be present with no value during startup.
                focus = connection.intern_atom("GAMESCOPE_FOCUS_DISPLAY", only_if_exists=True)
                app = connection.intern_atom("GAMESCOPE_FOCUSED_APP", only_if_exists=True)
                if (focus and app
                        and session.root.get_full_property(focus, X.AnyPropertyType) is not None
                        and session.root.get_full_property(app, Xatom.CARDINAL) is not None):
                    return session
            except (OSError, *X_ERRORS):
                pass
            with suppress(OSError, *X_ERRORS):
                session.close()
        return None

    def atom(self, name: str) -> int:
        if name not in self.atoms:
            self.atoms[name] = self.connection.intern_atom(name)
        return self.atoms[name]

    def property(self, name: str) -> bytes | int | None:
        prop = self.root.get_full_property(self.atom(name), X.AnyPropertyType)
        if prop is None or not len(prop.value):
            return None
        return prop.value if prop.format == 8 else int(prop.value[0])

    def watch_focus(self) -> None:
        self.focus_atoms = {self.atom(name) for name in FOCUS_PROPERTIES}
        self.root.change_attributes(event_mask=X.PropertyChangeMask)
        self.connection.sync()

    def focus_changed(self) -> bool:
        changed = False
        while self.connection.pending_events():
            event = self.connection.next_event()
            if event.type == X.PropertyNotify and event.atom in self.focus_atoms:
                changed = True
        return changed

    def focus(self) -> tuple[int, str | None]:
        app = self.property("GAMESCOPE_FOCUSED_APP")
        gfx = self.property("GAMESCOPE_FOCUSED_APP_GFX")
        panel_focused = app == PANEL_APP_ID
        if panel_focused:
            app = gfx
        if not isinstance(app, int) or app == 769 or gfx not in (None, app):
            return 0, None
        target = self.property("GAMESCOPE_FOCUS_DISPLAY")
        pointer = self.property("GAMESCOPE_MOUSE_FOCUS_DISPLAY")
        if not isinstance(target, bytes) or (not panel_focused and pointer not in (None, target)):
            return app, None
        return app, local_display(target.rstrip(b"\0").decode("ascii", errors="replace"))

    def zoom_available(self, name: str | None) -> bool:
        """Check the real X11 window owner's loaded layers before grabbing input."""
        pid = self.game_owner(name)
        try:
            return pid is not None and visiondeck_layer_loaded(pid)
        except OSError:
            return False

    def game_display(self) -> str | None:
        target = self.property("GAMESCOPE_FOCUS_DISPLAY")
        if isinstance(target, bytes):
            return local_display(target.rstrip(b"\0").decode("ascii", errors="replace"))
        return None

    def game_owner(self, name: str | None) -> int | None:
        if name is None:
            return None
        window = self.property("GAMESCOPE_FOCUSED_WINDOW")
        if not isinstance(window, int) or not window:
            return None
        try:
            connection = display.Display(name)
            try:
                if not connection.has_extension("X-Resource"):
                    return None
                reply = connection.res_query_client_ids([{"client": window, "mask": res.LocalClientPIDMask}])
                for identity in reply.ids:
                    if identity.spec.mask & res.LocalClientPIDMask and identity.value:
                        return identity.value[0]
            finally:
                connection.close()
        except (OSError, *X_ERRORS):
            pass
        return None

    def filters_available(self) -> bool:
        """Use the game display even if Gamescope routes the pointer elsewhere."""
        return self.zoom_available(self.game_display())

    def size(self) -> tuple[int, int]:
        geometry = self.root.get_geometry()
        return geometry.width, geometry.height

    def show(self, frame: Image.Image, size: tuple[int, int], *, bottom: bool = False) -> None:
        width, height = size
        if self.window is not None and self.passive != bottom:
            self.hide()
        if self.window is None:
            self._create_window(width, height, passive=bottom)
        else:
            self.window.configure(width=width, height=height)

        pixmap = self.window.create_pixmap(width, height, 32)
        gc = pixmap.create_gc(foreground=0)
        try:
            pixmap.fill_rectangle(gc, 0, 0, width, height)
            # Core PutImage requests have a 64 KiB limit on python-xlib.
            rows = max(1, 65520 // (frame.width * 4))
            x, y = (width - frame.width) // 2, (height - frame.height) // 2
            if bottom:
                y = max(0, height - frame.height - 20)
            for start in range(0, frame.height, rows):
                end = min(start + rows, frame.height)
                strip = frame.crop((0, start, frame.width, end))
                pixmap.put_image(gc, x, y + start, strip.width, strip.height,
                                 X.ZPixmap, 32, 0, strip.tobytes("raw", "BGRA"))
            self.window.change_attributes(background_pixmap=pixmap)
            self.window.map()
            self.window.clear_area()
            self.connection.sync()
        finally:
            gc.free()
            pixmap.free()
            self.connection.flush()

    def _create_window(self, width: int, height: int, *, passive: bool) -> None:
        screen = self.connection.screen()
        visual = next((v for depth in screen.allowed_depths if depth.depth == 32
                       for v in depth.visuals if v.visual_class == X.TrueColor
                       and (v.red_mask, v.green_mask, v.blue_mask) == (0xFF0000, 0xFF00, 0xFF)), None)
        if not visual or self.connection.display.info.image_byte_order != X.LSBFirst:
            raise RuntimeError("The Gamescope Xwayland server has no compatible ARGB visual.")
        self.colormap = self.root.create_colormap(visual.visual_id, X.AllocNone)
        self.window = self.root.create_window(
            0, 0, width, height, 0, 32, X.InputOutput, visual.visual_id,
            colormap=self.colormap, background_pixel=0, border_pixel=0,
        )
        self.window.set_wm_name("VisionDeck")
        self.passive = passive
        self.window.set_wm_hints(flags=Xutil.InputHint, input=int(not passive))
        if passive:
            if self.connection.has_extension("SHAPE"):
                self.window.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
            self.window.change_property(self.atom("GAMESCOPE_EXTERNAL_OVERLAY"), Xatom.CARDINAL, 32, [1])
        else:
            # Claim input on our own window only. Removing it returns focus to Gamescope.
            for name, value in (("STEAM_GAME", PANEL_APP_ID), ("STEAM_OVERLAY", 1), ("STEAM_INPUT_FOCUS", 1)):
                self.window.change_property(self.atom(name), Xatom.CARDINAL, 32, [value])

    def hide(self) -> None:
        if self.window is not None:
            self.window.destroy()
            self.colormap.free()
            self.window = self.colormap = None
            self.connection.flush()

    def close(self) -> None:
        self.connection.close()


def visiondeck_layer_loaded(pid: int) -> bool:
    with Path(f"/proc/{pid}/maps").open("rb") as mappings:
        return any(line.rstrip().removesuffix(b" (deleted)").endswith(b"/libvisiondeck_vkbasalt.so")
                   for line in mappings)


class GamePointer:
    def __init__(self) -> None:
        self.connection: display.Display | None = None

    def grab(self, name: str | None) -> None:
        if name is None:
            raise RuntimeError("Full-screen zoom needs an Xwayland game with a mouse trackpad layout.")
        connection = display.Display(name)
        try:
            result = connection.screen().root.grab_pointer(
                False, 0, X.GrabModeAsync, X.GrabModeAsync,
                X.NONE, X.NONE, X.CurrentTime,
            )
            if result != X.GrabSuccess:
                raise RuntimeError("The game is holding the mouse. Release it in the game's settings or menu.")
        except BaseException:
            connection.close()
            raise
        self.connection = connection

    def release(self) -> None:
        if self.connection is not None:
            connection, self.connection = self.connection, None
            # Closing this dedicated X connection also releases the server-side
            # grab if the process exits unexpectedly.
            connection.close()
