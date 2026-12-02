import os
import socket
import struct
from threading import Thread
from unittest.mock import Mock

import pytest
from vd_compositor import EFFECT, EFFECT_PROPERTY, TECHNIQUE_PROPERTY, Compositor, VisualRouter, open_reshade
from vd_compositor.wayland import INTERFACE, ReShadeConnection, array, message, words
from vd_visual.uniforms import UNIFORM_NAMES, uniform_vectors
from visiondeck_core import ScreenRegion, VisualFilterConfig
from visiondeck_core.models import FullscreenMagnifier


def test_wayland_registry_binding_and_uniform_wire_format():
    vectors = uniform_vectors(VisualFilterConfig())
    messages = [
        message(1, 1, words(2)),
        message(1, 0, words(3)),
        message(2, 0, words(27) + array(INTERFACE + b"\0") + words(1, 4)),
        message(4, 3, array(b"VDMaster\0") + array(vectors[0])),
        message(1, 0, words(5)),
    ]
    client, server = socket.socketpair()
    received = []

    def compositor():
        with server, server.makefile("rb") as stream:
            for index, request in enumerate(messages):
                received.append(stream.read(len(request)))
                if index == 1:
                    # Include another interface, then the Gamescope global.
                    server.sendall(
                        message(2, 0, words(7) + array(b"wl_compositor\0") + words(6))
                        + message(2, 0, words(27) + array(INTERFACE + b"\0") + words(1))
                        + message(3, 0, words(100))
                        + message(1, 1, words(3))
                    )
                elif index == len(messages) - 1:
                    server.sendall(message(5, 0, words(101)))

    worker = Thread(target=compositor)
    worker.start()
    try:
        link = ReShadeConnection(client)
        link.set_uniforms([("VDMaster", vectors[0])])
        link.synchronize()
    finally:
        client.close()
        worker.join(timeout=1)
    assert received == messages


@pytest.mark.parametrize("process_status", ["opengl", "unreadable", "unknown"])
def test_router_switches_focused_games_and_updates_only_changed_vectors(monkeypatch, tmp_path, process_status):
    layer_loaded = False

    def layer_status(pid):
        assert pid == 123
        if not layer_loaded and process_status == "unreadable":
            raise PermissionError("Cannot read process maps")
        return layer_loaded

    monkeypatch.setattr("vd_compositor.visiondeck_layer_loaded", layer_status)

    props = {TECHNIQUE_PROPERTY: 6}
    game = Mock()
    game.focus.return_value = (42, ":5")
    game.game_display.return_value = ":5"
    game.game_owner.return_value = None if process_status == "unknown" else 123
    game.property.side_effect = props.get
    game.atom.side_effect = lambda name: name
    game.root.change_property.side_effect = lambda name, type_, fmt, data: props.update({
        name: data if fmt == 8 else data[0],
    })
    game.root.delete_property.side_effect = lambda name: props.pop(name, None)
    monkeypatch.setattr("vd_compositor.Gamescope.connect", lambda: game)
    link = Mock()
    link.alive.return_value = True
    monkeypatch.setattr("vd_compositor.open_reshade", lambda _game, _dir: link)

    native = Mock()
    router = VisualRouter(native, Compositor(tmp_path))
    config = VisualFilterConfig.model_validate({"enabled": True, "filters": [{"kind": "edge"}]})
    router.set_context("steam-42")
    router.apply(config)
    router.refresh()
    assert router.backend == "gamescope"
    assert props[EFFECT_PROPERTY] == EFFECT.encode()
    assert props[TECHNIQUE_PROPERTY] == 0
    native.apply.assert_called_with(VisualFilterConfig())
    assert link.set_uniforms.call_args.args[0] == list(zip(UNIFORM_NAMES, uniform_vectors(config), strict=True))
    link.synchronize.assert_called_once()

    region = ScreenRegion(x=0.2, width=0.8)
    router.apply(config, selection=region)
    name, value = link.set_uniforms.call_args.args[0][0]
    assert name == "SelectionRect"
    assert value == struct.pack("<4f", 0.2, 0, 0.8, 1)
    assert len(link.set_uniforms.call_args.args[0]) == 1
    assert native.apply.call_count == 2

    # The process acquires the Vulkan layer later and gets the same active viewport.
    layer_loaded = True
    game.game_owner.return_value = 123
    router.refresh()
    assert router.backend == "vkbasalt"
    assert EFFECT_PROPERTY not in props and props[TECHNIQUE_PROPERTY] == 6
    native.apply.assert_called_with(config, fullscreen=None, selection=region)

    layer_loaded = False
    router.refresh()
    assert router.backend == "gamescope"
    game.focus.return_value = (0, None)
    router.refresh()
    assert router.backend == "unavailable"
    assert EFFECT_PROPERTY not in props
    router.close()
    link.close.assert_called_once()


def test_reshade_socket_fallback_prefers_the_matching_session(monkeypatch, tmp_path):
    monkeypatch.delenv("GAMESCOPE_WAYLAND_DISPLAY", raising=False)
    first = str(tmp_path / "gamescope-0")
    second = str(tmp_path / "gamescope-1")
    x11, server = socket.socketpair()
    game = Mock()
    game.connection.fileno.return_value = x11.fileno()
    x11_pid = os.getpid()
    second_pid = 10000001

    def credentials(connection):
        address = connection.getpeername()
        pid = {first: 10000000, second: second_pid}.get(address, x11_pid)
        return pid, os.getuid(), os.getgid()

    monkeypatch.setattr("vd_compositor.peer_credentials", credentials)
    monkeypatch.setattr("vd_compositor.ReShadeConnection", lambda connection: connection)
    with x11, server, socket.socket(socket.AF_UNIX) as first_listener, socket.socket(socket.AF_UNIX) as second_listener:
        first_listener.bind(first)
        first_listener.listen()
        with open_reshade(game, tmp_path) as link:
            assert link.getpeername() == first

        second_listener.bind(second)
        second_listener.listen()
        with pytest.raises(OSError, match="which Gamescope session"):
            open_reshade(game, tmp_path)

        second_pid = x11_pid
        with open_reshade(game, tmp_path) as link:
            assert link.getpeername() == second


def test_gamescope_zoom_and_cleanup_leave_unrelated_effect_intact(monkeypatch, tmp_path):
    monkeypatch.setattr("vd_compositor.visiondeck_layer_loaded", lambda pid: False)
    root = Mock()
    effect_path = b"Custom.fx"
    game = Mock(root=root)
    game.focus.return_value = (42, ":5")
    game.game_owner.return_value = 123
    game.property.side_effect = lambda name: effect_path if name == EFFECT_PROPERTY else None
    monkeypatch.setattr("vd_compositor.Gamescope.connect", lambda: game)
    fake_link = Mock()
    fake_link.alive.return_value = True
    open_link = Mock(return_value=fake_link)
    monkeypatch.setattr("vd_compositor.open_reshade", open_link)

    router = VisualRouter(Mock(), Compositor(tmp_path))
    router.set_context("steam-42")
    router.apply(VisualFilterConfig())
    router.refresh()
    assert router.backend == "unavailable"
    assert "another ReShade effect" in router.detail
    open_link.assert_not_called()
    root.delete_property.assert_not_called()

    effect_path = None
    router.refresh()
    assert router.backend == "gamescope"
    root.change_property.assert_not_called()  # A neutral profile costs no compositor pass.
    router.apply(VisualFilterConfig(), fullscreen=FullscreenMagnifier(zoom=2))
    assert router.compositor.active
    effect_path = b"Custom.fx"
    router.close()
    root.delete_property.assert_not_called()
