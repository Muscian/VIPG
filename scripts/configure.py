"""Materialize independent manifests and the per-user systemd units."""

import json
from pathlib import Path

from vd_compositor import install_shaders
from vd_visual import VkBasalt
from visiondeck_core import ProfileStore
from visiondeck_core.state import atomic_write
from visiondeck_daemon.paths import config_dir, data_dir


def main() -> None:
    data, config = data_dir(), config_dir()
    store = ProfileStore(config / "visiondeck/profiles")
    profile = store.get("global")
    VkBasalt(config / "vkBasalt", data / "shaders").apply(profile.visual)
    install_shaders(data / "shaders", Path.home())
    manifests = data.parent / "vulkan/implicit_layer.d"
    for arch, bits in [("x86_64", "64"), ("i686", "32")]:
        layer = {
            "name": "VK_LAYER_VISIONDECK_post_processing",
            "type": "GLOBAL",
            "api_version": "1.3.223",
            "implementation_version": "1",
            "description": "VisionDeck live vkBasalt",
            "library_arch": bits,
            "library_path": str(data / "native" / arch / "libvisiondeck_vkbasalt.so"),
            "functions": {
                "vkGetInstanceProcAddr": "vkBasalt_GetInstanceProcAddr",
                "vkGetDeviceProcAddr": "vkBasalt_GetDeviceProcAddr",
            },
            "enable_environment": {"ENABLE_VKBASALT": "1"},
            "disable_environment": {"DISABLE_VISIONDECK": "1"},
        }
        atomic_write(
            manifests / f"visiondeck-{arch}.json",
            json.dumps(
                {"file_format_version": "1.2.1", "layer": layer}, indent=2
            ).encode(),
        )
    for executable, placeholder in [("visiondeck-daemon", "@DAEMON@"), ("visiondeck-panel", "@PANEL@")]:
        unit = executable + ".service"
        service = Path(__file__).with_name(unit).read_text()
        binary = (
            str(data / "venv/bin" / executable)
            .replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("%", "%%")
            .replace("$", "$$")
        )
        atomic_write(config / "systemd/user" / unit, service.replace(placeholder, binary).encode())


if __name__ == "__main__":
    main()
