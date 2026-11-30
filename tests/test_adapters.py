import asyncio
import struct
from pathlib import Path
from unittest.mock import patch

from vd_tts import Speech
from vd_visual import VkBasalt
from visiondeck_core import ScreenReaderConfig, VisualFilterConfig


def test_uniforms_match_shader_slots(tmp_path: Path) -> None:
    shader = tmp_path / "shader dir"
    target = tmp_path / "config"
    v = VkBasalt(target, shader)
    cfg = VisualFilterConfig.model_validate(
        {
            "enabled": True,
            "zones": [{"invert": True}],
            "magnifier": {"enabled": True, "zoom": 3},
        }
    )
    v.apply(cfg)
    values = struct.unpack("<48f", (target / "visiondeck.bin").read_bytes())
    assert values[0] == 1 and values[8:11] == (1, 1, 3) and values[26] == 1
    assert str(shader) in (target / "visiondeck.conf").read_text()


async def test_manual_interrupts_and_discards_queued_auto(tmp_path: Path) -> None:
    speech = Speech(tmp_path)
    started, cancelled = asyncio.Event(), asyncio.Event()
    seen: list[str] = []

    async def waiting(text: str, cfg: ScreenReaderConfig) -> bytes:
        seen.append(text)
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()
        return b""

    with (
        patch.object(speech, "_audio", side_effect=waiting),
        patch("vd_tts.shutil.which", return_value="/mock"),
    ):
        await speech.speak("uno", ScreenReaderConfig(), False)
        await started.wait()
        await speech.speak("dos", ScreenReaderConfig(), False)
        started.clear()
        await speech.speak("manual", ScreenReaderConfig(), True)
        await started.wait()
        assert cancelled.is_set() and seen == ["uno", "manual"]
        await speech.close()
