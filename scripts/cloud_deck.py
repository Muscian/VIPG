"""Connect OpenSSH to the configured Steam Deck via Codex Cloud's tailnet proxy."""
import array
import base64
import ipaddress
import os
import shlex
import socket
import subprocess
import sys
import tempfile
from pathlib import Path


def deck_ip():
    raw = os.environ.get("VISIONDECK_TS_IP")
    if not raw:
        raise ValueError("Set VISIONDECK_TS_IP to the IPv4 address printed on the Deck")
    ip = ipaddress.IPv4Address(raw)
    if ip not in ipaddress.IPv4Network("100.64.0.0/10"):
        raise ValueError("VISIONDECK_TS_IP must be the Deck's Tailscale IPv4 address")
    return str(ip)


def tunnel(stream, ip):
    target = f"{ip}:22"
    stream.sendall(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode("ascii"))
    # Leave every byte after the headers (including an early SSH banner) in the socket.
    headers = bytearray()
    while not headers.endswith(b"\r\n\r\n"):
        byte = stream.recv(1)
        if not byte or len(headers) >= 16384:
            raise ValueError("Incomplete or oversized CONNECT response")
        headers.extend(byte)
    fields = headers.split(b"\r\n", 1)[0].split()
    if len(fields) < 2 or fields[1] != b"200":
        status = fields[1].decode("ascii", "replace") if len(fields) >= 2 else "unknown"
        raise ValueError(f"Cloud proxy refused CONNECT to {target} (HTTP {status})")


def pass_socket():
    with socket.create_connection(("proxy", 8088), timeout=10) as connection:
        tunnel(connection, deck_ip())
        connection.setblocking(True)
        with socket.socket(fileno=os.dup(1)) as openssh:
            openssh.sendmsg([b"\0"], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                                       array.array("i", [connection.fileno()]))])


def connect(command):
    ip = deck_ip()
    fields = os.environ.get("VISIONDECK_TS_HOST_KEY", "").split()
    if len(fields) != 2 or fields[0] != "ssh-ed25519":
        raise ValueError("Set VISIONDECK_TS_HOST_KEY to the two fields printed on the Deck")
    key = base64.b64decode(fields[1], validate=True)
    if len(key) != 51 or not key.startswith(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"):
        raise ValueError("Invalid Ed25519 host key")
    with tempfile.NamedTemporaryFile(mode="w") as known:
        known.write(f"{ip} {fields[0]} {fields[1]}\n")
        known.flush()
        proxy = shlex.join([sys.executable, str(Path(__file__).resolve()), "proxy"])
        return subprocess.run([
            "ssh", "-F", "/dev/null", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
            "-o", "PreferredAuthentications=none", "-o", "StrictHostKeyChecking=yes",
            "-o", "GlobalKnownHostsFile=/dev/null", "-o", f"UserKnownHostsFile={known.name}",
            "-o", "HostKeyAlgorithms=ssh-ed25519", "-o", "ProxyUseFdpass=yes",
            "-o", f"ProxyCommand={proxy}", "--", f"deck@{ip}",
            'export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"; ' + command,
        ]).returncode


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["proxy"]:
            pass_socket()
        elif len(sys.argv) == 3 and sys.argv[1] == "ssh":
            sys.exit(connect(sys.argv[2]))
        else:
            sys.exit("Use scripts/deck-test cloud-deck")
    except (ValueError, OSError) as exc:
        sys.exit(f"cloud-deck: {exc}")
