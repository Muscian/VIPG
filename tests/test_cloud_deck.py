import array
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from scripts import cloud_deck


def test_openssh_fdpass_preserves_first_ssh_packet(monkeypatch):
    # Exercise the ProxyUseFdpass ABI with real sockets and a CONNECT peer.
    monkeypatch.setenv("VISIONDECK_TS_IP", "100.64.12.34")
    proxy, connection = socket.socketpair()
    client, child = socket.socketpair()
    with proxy, connection, client, child:
        proxy.settimeout(5)
        client.settimeout(5)
        bootstrap = """
import runpy, socket, sys
transport = socket.socket(fileno=int(sys.argv.pop()))
socket.create_connection = lambda *a, **kw: transport
runpy.run_path(sys.argv.pop(1), run_name='__main__')
"""
        with subprocess.Popen(
            [sys.executable, "-c", bootstrap, str(Path(cloud_deck.__file__)), "proxy", str(connection.fileno())],
            pass_fds=(connection.fileno(),), stdout=child,
        ) as process:
            with proxy.makefile("rb") as request:
                assert request.readline() == b"CONNECT 100.64.12.34:22 HTTP/1.1\r\n"
                assert request.readline() == b"Host: 100.64.12.34:22\r\n"
                assert request.readline() == b"\r\n"
            proxy.sendall(b"HTTP/1.1 200 OK\r\n\r\nSSH-2.0-test\r\n")
            _, fds, _, _ = client.recvmsg(1, socket.CMSG_SPACE(array.array("i").itemsize))
            level, kind, raw = fds[0]
            assert (level, kind) == (socket.SOL_SOCKET, socket.SCM_RIGHTS)
            with socket.socket(fileno=array.array("i", raw)[0]) as ssh:
                assert ssh.recv(100) == b"SSH-2.0-test\r\n"
            assert process.wait(timeout=5) == 0


def test_proxy_denial():
    proxy, connection = socket.socketpair()
    with proxy, connection:
        proxy.sendall(b"HTTP/1.1 403 Forbidden\r\n\r\n")
        with pytest.raises(ValueError, match="403"):
            cloud_deck.tunnel(connection, "100.64.12.34")


def test_require_paired_deck(monkeypatch):
    monkeypatch.setenv("VISIONDECK_TS_IP", "127.0.0.1")
    with pytest.raises(ValueError, match="Tailscale IPv4"):
        cloud_deck.deck_ip()
    monkeypatch.setenv("VISIONDECK_TS_IP", "100.64.12.34")
    monkeypatch.setenv("VISIONDECK_TS_HOST_KEY", "ssh-ed25519 YWJj")
    with pytest.raises(ValueError, match="Invalid Ed25519"):
        cloud_deck.connect("true")
