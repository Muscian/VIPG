import asyncio
import mmap
import os
import select
import shutil
import struct
import subprocess
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from PIL import Image
from vd_gamescope import PanelSession, monitor
from vd_gamescope.controls import (
    A, B, DOWN, EVIOCGRAB, L4, L5, QUICK_ACCESS, R4, R5, REAR, RIGHT_TOUCH,
    UP, GamepadGrab, MenuButtons, RearButtons, RegionControls, Sample, ZoomControls, decode,
)
from vd_gamescope.gamescope import PANEL_APP_ID, GamePointer, Gamescope
from vd_gamescope.menu import Menu, profile_toast
from visiondeck_core.models import FullscreenMagnifier, ScreenRegion, VisualFilterConfig
from Xlib import X, Xatom, display, error
from Xlib.ext import xtest


def test_deck_report_decodes_rear_buttons_and_right_touch():
    report = bytearray(64)
    report[:4] = b"\x01\x00\x09\x38"
    struct.pack_into("<Q", report, 8, L4 | R5 | RIGHT_TOUCH | (1 << 7))
    struct.pack_into("<hh", report, 20, 16384, -8192)
    struct.pack_into("<hhhh", report, 48, -8192, 16384, 8192, -16384)
    sample = decode(report)
    assert sample.rear == L4 | R5
    assert sample.touch == (0.25, 0.125)
    assert sample.buttons == A
    assert sample.left == (-0.25, -0.5) and sample.right == (0.25, 0.5)
    struct.pack_into("<Q", report, 8, R4 | L5)
    sample = decode(report)
    assert sample.rear == R4 | L5
    assert sample.touch is None
    assert decode(report[:25]) is None
    report[2] = 1
    assert decode(report) is None


def test_menu_uses_dpad_and_stick_and_commits_a_b_on_release():
    menu = MenuButtons()
    assert menu.update(Sample(0, buttons=B), 0) is None
    assert menu.update(Sample(0), 0.1) is None
    assert menu.update(Sample(0, buttons=UP), 1) == "previous"
    assert menu.update(Sample(0, buttons=UP), 1.1) is None
    assert menu.update(Sample(0, buttons=UP), 1.4) == "previous"
    stick_down = Sample(0, left=(0, 22000 / 32768))
    assert menu.update(stick_down, 1.45, use_stick=False) is None
    assert menu.update(stick_down, 1.5) == "next"
    assert menu.update(Sample(0, buttons=DOWN), 1.6) is None
    assert menu.update(Sample(0, buttons=A), 2) is None
    assert menu.update(Sample(0), 2.2) == "select"
    assert menu.update(Sample(0, buttons=B), 3) is None
    assert menu.update(Sample(0), 3.2) == "back"
    assert menu.update(Sample(0, buttons=QUICK_ACCESS), 4) == "close"


def test_gamepad_capture_tracks_devices_and_releases_all_open_descriptors(monkeypatch):
    first, second = Path("/dev/input/event0"), Path("/dev/input/event1")
    discover = Mock(return_value={first})
    open_device, ioctl, close = Mock(side_effect=[10, 11]), Mock(), Mock()
    monkeypatch.setattr("vd_gamescope.controls.gamepad_nodes", discover)
    monkeypatch.setattr("vd_gamescope.controls.os", Mock(
        open=open_device, close=close, O_RDONLY=os.O_RDONLY, O_NONBLOCK=os.O_NONBLOCK, O_CLOEXEC=os.O_CLOEXEC,
    ))
    monkeypatch.setattr("vd_gamescope.controls.fcntl.ioctl", ioctl)
    grab = GamepadGrab()
    grab.refresh()
    ioctl.assert_called_once_with(10, EVIOCGRAB, 1)
    assert grab.handles == {first: 10}
    discover.return_value = {second}
    grab.refresh()
    assert grab.handles == {second: 11}
    close.assert_called_once_with(10)
    grab.release()
    close.assert_called_with(11)
    assert not grab.handles


def test_four_button_hold_takes_priority_over_both_right_grips():
    rear = RearButtons()
    samples = [
        (0, 0), (R4, 1), (R4, 2), (R4 | R5, 3), (R4 | R5 | L4, 4),
        (REAR, 5), (REAR, 5.24), (REAR, 5.25), (REAR, 6),
        (R5 | L4 | L5, 7), (REAR, 8), (REAR, 9), (R5, 10), (0, 11),
        (REAR, 12), (REAR, 12.25), (0, 13),
    ]
    assert [rear.update(*sample) for sample in samples] == [
        None, None, None, None, None, None, None, "panel", None,
        None, None, None, None, None, None, "panel", None,
    ]


@pytest.mark.parametrize(("button", "action"), [
    (R4, "increase"), (R5, "decrease"), (L4, "previous"), (L5, "next"),
])
def test_single_press_waits_for_release_and_never_repeats(button, action):
    rear = RearButtons()
    assert rear.update(button, 0) is None  # Held while gaining focus.
    assert rear.update(0, 1) is None
    assert rear.update(button, 2) is None
    assert rear.update(button, 8) is None
    assert rear.update(0, 9) == action
    assert rear.update(0, 10) is None
    assert rear.update(REAR, 11) is None
    assert rear.update(button, 11.1) is None  # A short chord never becomes a single.
    assert rear.update(0, 11.2) is None


def test_centered_zoom_preserves_the_view_and_clamps_at_each_edge():
    zoom = ZoomControls()
    zoom.swipe((0.25, 0.25))  # Trackpad input at 1× is ignored.
    zoom.view = zoom.step(1)
    view = zoom.view.source()
    assert (view.x, view.y, view.width, view.height) == pytest.approx((1/6, 1/6, 2/3, 2/3))
    zoom.swipe((0, 0))  # First contact only sets the origin.
    assert zoom.view == FullscreenMagnifier(zoom=1.5)
    zoom.swipe((0.10, -0.10))
    assert (zoom.view.x, zoom.view.y) == pytest.approx((0.60, 0.40))
    zoom.view = zoom.step(1)
    assert (zoom.view.zoom, zoom.view.x, zoom.view.y) == pytest.approx((2, 0.60, 0.40))
    zoom.swipe((0.49, -0.49))
    assert (zoom.view.x, zoom.view.y) == (0.75, 0.25)
    zoom.swipe(None)
    zoom.swipe((0.49, -0.49))
    zoom.swipe((-0.49, 0.49))
    assert (zoom.view.x, zoom.view.y) == (0.25, 0.75)
    zoom.view = zoom.step(-1)
    assert (zoom.view.x, zoom.view.y) == pytest.approx((1/3, 2/3))
    zoom.view = zoom.step(-1)
    zoom.swipe((0.49, -0.49))
    assert zoom.touch is None
    assert zoom.view.source().model_dump() == {"x": 0, "y": 0, "width": 1, "height": 1}
    assert zoom.step(1) == FullscreenMagnifier(zoom=1.5)


@pytest.fixture
def panel():
    panel = PanelSession(Mock(), AsyncMock(), Mock(close=AsyncMock()))
    panel.focus = (42, ":5")
    panel.gamescope.zoom_available.return_value = True
    panel.gamescope.filters_available.return_value = True
    panel.pointer = Mock()
    panel.gamepads = Mock()
    panel.client.request = AsyncMock(return_value={
        "auto": True, "key": "steam-42", "profile": {"visual": {"enabled": True}},
    })
    return panel


async def test_face_navigation_announces_checkboxes_and_restores_input(panel):
    await panel.action("panel")
    panel.gamepads.refresh.assert_called_once()
    assert "VisionDeck. Profile steam-42" in panel.narration.announce.call_args.args[0]
    assert "Enable visual filters. Checked. 1 of 6." in panel.narration.announce.call_args.args[0]
    await panel.action("next")
    panel.narration.announce.assert_called_with("Regional filters. 2 of 6.")
    await panel.action("select")
    assert panel.menu.page == "filters"
    assert "Regional filters. Profile steam-42" in panel.narration.announce.call_args.args[0]
    await panel.action("next")
    panel.narration.announce.assert_called_with("Subtitle magnifier. Unchecked. 2 of 2.")
    await panel.action("repeat")
    assert "B to go back" in panel.narration.announce.call_args.args[0]
    await panel.action("back")
    assert panel.visible and panel.menu.page == "home" and panel.menu.index == 1
    await panel.action("back")
    assert not panel.visible
    panel.gamepads.release.assert_called_once()
    panel.narration.close.assert_awaited_once()


async def test_panel_close_and_return_to_one_times_restore_game_input(panel):
    await panel.action("increase")
    panel.pointer.grab.assert_called_once_with(":5")
    panel.link.apply.assert_awaited_once_with("steam-42", FullscreenMagnifier(zoom=1.5))
    await panel.action("panel")
    assert panel.visible
    await panel.action("next")
    assert panel.menu.index == 1
    await panel.action("decrease")  # Close the panel before reducing zoom.
    assert not panel.visible
    panel.pointer.release.assert_not_called()
    await panel.action("decrease")
    assert panel.zoom.view == FullscreenMagnifier()
    panel.link.apply.assert_awaited_with("steam-42", FullscreenMagnifier())
    panel.pointer.release.assert_called_once()
    panel.link.close.assert_awaited_once()


async def test_focus_loss_or_ipc_failure_releases_the_game_pointer(panel):
    await panel.change_zoom(1)
    await panel.deactivate()
    panel.pointer.release.assert_called_once()
    panel.link.close.assert_awaited_once()
    assert not panel.visible
    assert not panel.rear.armed
    panel.link.apply.side_effect = OSError("Service unavailable")
    await panel.change_zoom(1)
    assert panel.pointer.release.call_count == 2
    assert panel.zoom.view.zoom == 1
    assert panel.visible and panel.menu.message == "Service unavailable"


async def test_failed_pointer_grab_keeps_the_unmagnified_game(panel):
    panel.pointer.grab.side_effect = RuntimeError("Game has exclusive mouse access")
    await panel.change_zoom(1)
    panel.link.apply.assert_not_awaited()
    assert panel.zoom.view.zoom == 1
    assert panel.visible and panel.menu.message == "Game has exclusive mouse access"


async def test_game_without_vulkan_layer_keeps_its_pointer_and_opens_the_panel(panel):
    panel.gamescope.zoom_available.return_value = False
    await panel.action("increase")
    panel.pointer.grab.assert_not_called()
    panel.link.apply.assert_not_awaited()
    assert not panel.visible
    await panel.action("panel")
    assert panel.visible
    assert panel.key == "steam-42"
    assert not panel.menu.zoom_available


async def test_compositor_renderer_allows_zoom_without_a_vulkan_layer(panel):
    panel.gamescope.zoom_available.return_value = False
    panel.gamescope.filters_available.return_value = False
    panel.client.request.return_value["visual_backend"] = "gamescope"
    panel.client.request.return_value["profile"]["visual"]["enabled"] = False
    await panel.action("increase")
    panel.pointer.grab.assert_called_once_with(":5")
    panel.link.apply.assert_awaited_once_with("steam-42", FullscreenMagnifier(zoom=1.5))
    await panel.action("panel")
    assert panel.filters_available and panel.menu.zoom_available


async def test_panel_shows_and_announces_why_the_renderer_is_unavailable(panel):
    state = panel.client.request.return_value
    state.update(visual_backend="unavailable", visual_error="Gamescope does not expose the ReShade protocol.")
    await panel.action("panel")
    assert panel.menu.subtitle() == state["visual_error"]
    assert state["visual_error"] in panel.narration.announce.call_args.args[0]
    assert not panel.filters_available and not panel.menu.zoom_available

    panel.focus = (42, None)
    state.update(visual_backend="gamescope", visual_error="")
    await panel.refresh()
    assert panel.filters_available and not panel.menu.zoom_available
    assert "Xwayland pointer" in panel.menu.subtitle()


async def test_panel_follows_two_games_without_launch_options(panel):
    panel.focus = (0, None)
    panel.gamescope.focus.return_value = (0, None)
    panel.gamescope.focus_changed.return_value = True
    panel.gamescope.zoom_available.return_value = False
    panel.draw = Mock()
    panel.deck = Mock(handles=[])
    panel.deck.open.side_effect = lambda: panel.deck.handles.append(1)
    panel.deck.close.side_effect = panel.deck.handles.clear
    buttons = 0
    panel.deck.samples.side_effect = lambda: [Sample(buttons)]

    async def state(*args):
        return {"auto": True, "key": f"steam-{panel.focus[0]}", "profile": {}}

    panel.client.request.side_effect = state

    async def until(condition):
        async with asyncio.timeout(1):
            while not condition():
                await asyncio.sleep(0.01)

    stop = asyncio.Event()
    running = asyncio.create_task(panel.run(stop))
    try:
        await until(lambda: panel.gamescope.watch_focus.called)
        panel.deck.open.assert_not_called()
        for focus in ((42, ":5"), (81, None)):
            buttons = 0
            panel.gamescope.focus.return_value = focus
            await until(lambda: panel.focus == focus and panel.rear.armed)
            assert not panel.visible
            buttons = REAR
            await until(lambda: panel.visible and panel.draw.called)
            assert panel.key == f"steam-{focus[0]}"
            panel.draw.reset_mock()
        panel.gamescope.focus.return_value = (0, None)
        await until(lambda: not panel.visible)
        assert not panel.deck.handles
        panel.pointer.grab.assert_not_called()
    finally:
        stop.set()
        await running


async def test_panel_service_waits_for_gaming_mode_and_reconnects(monkeypatch):
    previous, current = Mock(), Mock()
    stop = asyncio.Event()
    connect = Mock(side_effect=[None, previous, current])
    monkeypatch.setattr(Gamescope, "connect", connect)

    async def session(self, event):
        if self.gamescope is previous:
            raise error.ConnectionClosedError("Xwayland stopped")
        event.set()

    monkeypatch.setattr(PanelSession, "run", session)
    async with asyncio.timeout(5):
        await monitor(stop)
    assert connect.call_count == 3
    previous.close.assert_called_once()
    current.close.assert_called_once()


async def test_panel_uses_the_active_game_profile_and_releases_zoom_when_disabled(panel):
    await panel.change_zoom(1)
    await panel.action("panel")
    panel.client.request.return_value = {
        "key": "steam-42", "profile": {"visual": {"enabled": False}},
    }
    await panel.action("increase")
    panel.client.request.assert_awaited_with("PATCH", "/v1/profile", {
        "key": "steam-42", "patch": {"visual": {"enabled": False}}, "revision": 0,
    })
    assert panel.zoom.view.zoom == 1
    panel.pointer.release.assert_called_once()


def test_sticks_move_only_their_own_corner_and_keep_the_rectangle_contained():
    view = RegionControls(ScreenRegion())
    original = view.region
    view.move(Sample(0, left=(0.1, -0.1)), 0.05)
    assert view.region == original
    for _ in range(60):
        view.move(Sample(0, left=(1, 1)), 0.05)
    assert view.region.x + view.region.width == pytest.approx(original.x + original.width)
    assert view.region.y + view.region.height == pytest.approx(original.y + original.height)
    assert view.region.width == pytest.approx(0.03)
    lower = view.region.x, view.region.y
    for _ in range(60):
        view.move(Sample(0, right=(1, 1)), 0.05)
    assert (view.region.x, view.region.y) == pytest.approx(lower)
    assert view.region.x + view.region.width == view.region.y + view.region.height == 1


async def test_region_editor_cancels_without_saving_and_accepts_both_corners(panel):
    visual = VisualFilterConfig().model_dump()
    state = {"auto": True, "key": "steam-42", "profile": {"visual": visual},
             "default_visual": visual, "visual_revision": 4}
    panel.client.request.return_value = state
    panel.region_link = AsyncMock()
    await panel.action("panel")
    await panel.action("next")
    await panel.action("increase")  # Regional filters
    await panel.action("increase")  # Add filter
    await panel.action("increase")  # Gamma and contrast
    panel.menu.index = 3
    await panel.action("increase")  # Select rectangle in game
    panel.region_link.apply.assert_awaited_once()
    assert "A or R4 saves" in panel.narration.announce.call_args.args[0]
    panel.gamepads.release.assert_not_called()
    await panel.action("back")
    assert panel.region is None and panel.menu.draft.region == ScreenRegion()
    assert all(call.args[0] == "GET" for call in panel.client.request.await_args_list)

    await panel.action("select")
    panel.region.move(Sample(0, left=(0.8, -0.8), right=(0.9, 0.9)), 0.05)
    selected = panel.region.region
    await panel.action("select")
    method, route, data = panel.client.request.await_args.args
    assert (method, route, data["revision"]) == ("PATCH", "/v1/profile", 4)
    assert data["patch"]["visual"]["filters"][0]["region"] == selected.model_dump()
    assert panel.region is None and panel.menu.page == "filters"


async def test_left_grips_cycle_while_the_panel_is_closed_and_zoomed(panel):
    await panel.change_zoom(1)
    panel.client.request.return_value = {
        "key": "steam-42", "profile": {"visual": {"enabled": False}},
        "library": [{"id": "demo", "name": "Dark menus"}], "active_saved": "demo", "carousel": ["demo"],
    }
    await panel.action("next")
    panel.client.request.assert_awaited_with("POST", "/v1/cycle-profile", {"key": "steam-42", "direction": 1})
    await panel.action("previous")
    panel.client.request.assert_awaited_with("POST", "/v1/cycle-profile", {"key": "steam-42", "direction": -1})
    assert not panel.visible and panel.zoom.view.zoom == 1.5 and panel.toast_until
    panel.pointer.release.assert_not_called()


@pytest.fixture
def xvfb():
    binary = shutil.which("Xvfb")
    if binary is None:
        pytest.skip("Xvfb is required for real X11 drawing and pointer events")
    reader, writer = os.pipe()
    try:
        server = subprocess.Popen(
            [binary, "-displayfd", str(writer), "-screen", "0", "1280x800x24", "-nolisten", "tcp"],
            pass_fds=(writer,),
        )
        try:
            assert select.select([reader], [], [], 3)[0], "Xvfb did not start"
            yield ":" + os.read(reader, 16).decode().strip()
        finally:
            server.terminate()
            server.wait(timeout=3)
    finally:
        os.close(writer)
        os.close(reader)


def test_x11_overlay_and_real_pointer_event_recovery(xvfb, monkeypatch, tmp_path):
    game = display.Display(xvfb)
    root = game.screen().root
    for name, value in (("GAMESCOPE_FOCUS_DISPLAY", xvfb), ("GAMESCOPE_MOUSE_FOCUS_DISPLAY", xvfb)):
        root.change_property(game.intern_atom(name), Xatom.CARDINAL, 8, value.encode() + b"\0")
    for name in ("GAMESCOPE_FOCUSED_APP", "GAMESCOPE_FOCUSED_APP_GFX"):
        root.change_property(game.intern_atom(name), Xatom.CARDINAL, 32, [42])
    game.sync()
    monkeypatch.setenv("DISPLAY", xvfb)
    gamescope = Gamescope.connect()
    assert gamescope.focus() == (42, xvfb)
    gamescope.watch_focus()
    pointer = GamePointer()
    try:
        window = root.create_window(0, 0, 1280, 800, 0, 24, X.InputOutput,
                                    X.CopyFromParent, event_mask=X.PointerMotionMask)
        window.map()
        window.set_input_focus(X.RevertToParent, X.CurrentTime)
        root.change_property(game.intern_atom("GAMESCOPE_FOCUSED_WINDOW"), Xatom.CARDINAL, 32, [window.id])
        game.sync()
        assert not gamescope.zoom_available(xvfb)
        layer = tmp_path / "libvisiondeck_vkbasalt.so"
        layer.write_bytes(b"A file mapping stands in for the Vulkan layer.")
        with layer.open("rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ):
            assert gamescope.zoom_available(xvfb)
            assert gamescope.filters_available()

        def motion(x: int) -> list[int]:
            xtest.fake_input(game, X.MotionNotify, x=x, y=10)
            game.sync()
            return [game.next_event().type for _ in range(game.pending_events())]

        assert X.MotionNotify in motion(20)
        pointer.grab(xvfb)
        assert X.MotionNotify not in motion(30)
        pointer.release()
        assert X.MotionNotify in motion(40)

        size = gamescope.size()
        gamescope.show(Menu().render(size, "steam-42", 1.5), size)
        overlay = gamescope.window
        for name, value in (("STEAM_OVERLAY", 1), ("STEAM_INPUT_FOCUS", 1), ("STEAM_GAME", PANEL_APP_ID)):
            prop = overlay.get_full_property(game.intern_atom(name), Xatom.CARDINAL)
            assert list(prop.value) == [value]
        pixels = overlay.get_image(0, 0, *size, X.ZPixmap, 0xFFFFFFFF).data
        screenshot = Image.frombytes("RGBA", size, pixels, "raw", "BGRA")
        assert screenshot.getpixel((5, 5)) == (0, 0, 0, 255)
        assert screenshot.getpixel((640, 208)) == (255, 255, 255, 255)
        assert screenshot.getpixel((640, 240)) == (0, 0, 0, 255)
        assert screenshot.getpixel((71, 224)) == (255, 255, 255, 255)
        assert X.MotionNotify not in motion(50)
        root.change_property(game.intern_atom("GAMESCOPE_FOCUSED_APP"), Xatom.CARDINAL, 32, [PANEL_APP_ID])
        game.sync()
        assert gamescope.focus_changed()
        assert gamescope.focus() == (42, xvfb)
        gamescope.show(profile_toast(size, "Dark menus"), size, bottom=True)
        overlay = gamescope.window
        prop = overlay.get_full_property(game.intern_atom("GAMESCOPE_EXTERNAL_OVERLAY"), Xatom.CARDINAL)
        assert list(prop.value) == [1]
        assert overlay.get_full_property(game.intern_atom("STEAM_INPUT_FOCUS"), Xatom.CARDINAL) is None
        pixels = overlay.get_image(0, 0, *size, X.ZPixmap, 0xFFFFFFFF).data
        assert Image.frombytes("RGBA", size, pixels, "raw", "BGRA").getpixel((5, 5)) == (0, 0, 0, 0)
        assert X.MotionNotify in motion(60)
        gamescope.hide()
        root.change_property(game.intern_atom("GAMESCOPE_FOCUSED_APP"), Xatom.CARDINAL, 32, [769])
        game.sync()
        assert gamescope.focus_changed()
        assert gamescope.focus() == (0, None)
    finally:
        pointer.release()
        gamescope.close()
        game.close()
