"""Build the desktop download, local Decky ZIP, and Decky store source tree."""

import argparse
import base64
import gzip
import hashlib
import io
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
PANEL = ROOT / "adapters/ui-decky"

# The standalone panel ships with the runtime. Decky has its own optional ZIP.
RUNTIME = [
    "LICENSE",
    "pyproject.toml",
    "apps/daemon",
    "packages",
    "adapters/capture-pipewire",
    "adapters/context-steamos",
    "adapters/ocr-rapidocr",
    "adapters/tts-piper",
    "adapters/ui-gamescope",
    "adapters/visual-gamescope",
    "adapters/visual-retroarch",
    "adapters/visual-vkbasalt/__init__.py",
    "adapters/visual-vkbasalt/uniforms.py",
    "adapters/visual-vkbasalt/native",
    "shaders",
    "scripts/configure.py",
    "scripts/download-models.py",
    "scripts/emudeck.sh",
    "scripts/launch",
    "scripts/native.sha256",
    "scripts/setup-steamos.sh",
    "scripts/uninstall-steamos.sh",
    "scripts/visiondeck-daemon.service",
    "scripts/visiondeck-panel.service",
    "docs/THIRD_PARTY.md",
]


def installation_guide() -> bytes:
    docs = ROOT / "docs"
    css = (docs / "install-guide.css").read_text(encoding="utf-8")
    diagram = base64.b64encode((docs / "regions.svg").read_bytes()).decode("ascii")
    source = (docs / "INSTALLATION_STEAM_DECK.md").read_text(encoding="utf-8")
    source = source.replace("(regions.svg)", f"(data:image/svg+xml;base64,{diagram})")
    body = markdown.markdown(source, extensions=["fenced_code", "tables", "toc"])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VisionDeck on Steam Deck</title>
<style>{css}</style>
</head>
<body>
<main>{body}</main>
</body>
</html>
""".encode("utf-8")


def add_runtime(archive: tarfile.TarFile) -> None:
    for name in RUNTIME:
        source = ROOT / name
        for path in sorted(source.rglob("*")) if source.is_dir() else [source]:
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            entry = archive.gettarinfo(str(path), path.relative_to(ROOT).as_posix())
            entry.uid = entry.gid = entry.mtime = 0
            entry.uname = entry.gname = ""
            entry.mode = 0o644
            with path.open("rb") as stream:
                archive.addfile(entry, stream)


def desktop_launcher(url: str, revision: str, channel: str) -> str:
    source = (ROOT / "scripts/install-desktop.sh").read_bytes()
    bootstrap = base64.b64encode(source).decode("ascii")
    name = "Install VisionDeck"
    if channel != "versioned":
        name += f" ({channel.title()})"
    # Desktop Entry Exec does not support multi-line shell scripts.
    return f"""#!/usr/bin/env xdg-open
[Desktop Entry]
Type=Application
Name={name}
Comment=Install VisionDeck on Steam Deck
Icon=preferences-desktop-accessibility
Terminal=false
Exec=bash -c "echo {bootstrap} | base64 -d | bash -s -- {url} {revision} {channel}"
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for build artifacts")
    parser.add_argument("--channel", choices=("versioned", "stable", "snapshot"), default="versioned")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    release = output / "release"
    release.mkdir()
    version = json.loads((PANEL / "package.json").read_text())["version"]
    runtime = release / "VisionDeck-SteamOS.tar.gz"
    with runtime.open("wb") as file:
        with gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                add_runtime(archive)
                guide = installation_guide()
                guide_entry = tarfile.TarInfo("docs/install-guide.html")
                guide_entry.size = len(guide)
                archive.addfile(guide_entry, io.BytesIO(guide))
                if args.channel != "versioned":
                    commit = subprocess.check_output(
                        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                    ).strip()
                    metadata = json.dumps({
                        "channel": args.channel, "commit": commit, "version": version,
                    }).encode()
                    entry = tarfile.TarInfo("visiondeck-build.json")
                    entry.size = len(metadata)
                    archive.addfile(entry, io.BytesIO(metadata))
    runtime.chmod(0o644)
    revision = hashlib.sha256(runtime.read_bytes()).hexdigest()
    tag = f"v{version}" if args.channel == "versioned" else args.channel
    url = f"https://github.com/Muscian/VIPG/releases/download/{tag}/{runtime.name}"
    launcher = release / "Install-VisionDeck.desktop"
    launcher.write_text(desktop_launcher(url, revision, args.channel), encoding="utf-8")
    launcher.chmod(0o755)

    store = output / "decky-source"
    store.mkdir()
    for name in ("src", "package.json", "plugin.json", "pnpm-lock.yaml",
                 "rollup.config.js", "tsconfig.json", "main.py", "visiondeck_setup.py"):
        source = PANEL / name
        if source.is_dir():
            shutil.copytree(source, store / name)
        else:
            shutil.copy2(source, store / name)
    licenses = [(ROOT / "LICENSE").read_text(), (PANEL / "DECKY-API-LICENSE").read_text()]
    (store / "LICENSE").write_text("\n\n".join(licenses), encoding="utf-8")
    # Decky CLI 0.0.7 copies defaults/ into the root of the installed ZIP.
    defaults = store / "defaults"
    defaults.mkdir()
    shutil.copy2(runtime, defaults / "runtime.tar.gz")
    (defaults / "runtime.sha256").write_text(revision + "\n", encoding="ascii")
    shutil.copy2(ROOT / "docs/DECKY.md", store / "README.md")

    # The store builder copies these files as a different user.
    for path in store.rglob("*"):
        path.chmod(0o755 if path.is_dir() else 0o644)

    # The testing ZIP mirrors the store's file layout.
    subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=PANEL, check=True)
    subprocess.run(["npm", "run", "build"], cwd=PANEL, check=True)
    stage = output / "staging" / "VisionDeck"
    stage.mkdir(parents=True)
    for name in ("main.py", "visiondeck_setup.py", "package.json", "plugin.json", "LICENSE", "README.md"):
        shutil.copy2(store / name, stage / name)
    shutil.copytree(PANEL / "dist", stage / "dist")
    shutil.copytree(defaults, stage, dirs_exist_ok=True)
    zip_path = Path(shutil.make_archive(
        str(release / "VisionDeck-Decky"), "zip", stage.parent, stage.name
    ))
    zip_path.chmod(0o644)
    shutil.rmtree(stage.parent)


if __name__ == "__main__":
    main()
