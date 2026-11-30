import asyncio
import json
import shutil
import struct
import sys
from pathlib import Path

from visiondeck_core import ScreenReaderConfig

VOICES = {"es": "es_ES-davefx-medium.onnx", "en": "en_US-lessac-medium.onnx"}


async def stop(process: asyncio.subprocess.Process | None) -> None:
    if process and process.returncode is None:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        await process.wait()


class Speech:
    def __init__(self, models: Path) -> None:
        self.models = models
        self.synth: asyncio.subprocess.Process | None = None
        self.player: asyncio.subprocess.Process | None = None
        self.task: asyncio.Task | None = None
        self.pending: tuple[str, ScreenReaderConfig] | None = None
        self.error = ""
        self.backend = "idle"

    async def cancel(self) -> None:
        self.pending = None
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)
        self.task = None

    async def close(self) -> None:
        await self.cancel()
        await stop(self.synth)
        self.synth = None

    async def _audio(self, text: str, cfg: ScreenReaderConfig) -> bytes:
        model = VOICES[cfg.language]
        if (self.models / model).is_file() and (
            self.models / (model + ".json")
        ).is_file():
            self.backend = "piper"
            if self.synth is None or self.synth.returncode is not None:
                self.synth = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-m",
                    "vd_tts.worker",
                    str(self.models),
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                )
            assert self.synth.stdin and self.synth.stdout
            try:
                self.synth.stdin.write(
                    json.dumps(
                        {"model": model, "text": text, "rate": cfg.rate}
                    ).encode()
                    + b"\n"
                )
                await self.synth.stdin.drain()
                (size,) = struct.unpack("!I", await self.synth.stdout.readexactly(4))
                return await self.synth.stdout.readexactly(size)
            except BaseException:
                await stop(self.synth)
                self.synth = None
                raise
        self.backend = "espeak-ng"
        self.player = await asyncio.create_subprocess_exec(
            "espeak-ng",
            "--stdout",
            "--stdin",
            "-v",
            cfg.language,
            "-s",
            str(round(175 * cfg.rate)),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
        )
        audio, _ = await self.player.communicate(text.encode())
        if self.player.returncode:
            raise RuntimeError("espeak-ng failed")
        return audio

    async def _run(self) -> None:
        try:
            while self.pending:
                text, cfg = self.pending
                self.pending = None
                audio = await self._audio(text, cfg)
                args = (
                    ["pw-play", "-"]
                    if shutil.which("pw-play")
                    else ["aplay", "-q", "-"]
                )
                self.player = await asyncio.create_subprocess_exec(
                    *args, stdin=asyncio.subprocess.PIPE
                )
                await self.player.communicate(audio)
                if self.player.returncode:
                    raise RuntimeError("Could not play audio")
                self.error = ""
        except Exception as exc:
            self.error = str(exc)
        finally:
            await stop(self.player)
            self.player = None

    async def speak(self, text: str, config: ScreenReaderConfig, manual: bool) -> None:
        if manual:
            await self.cancel()
        model = self.models / VOICES[config.language]
        if not (
            model.is_file() and Path(str(model) + ".json").is_file()
        ) and not shutil.which("espeak-ng"):
            raise RuntimeError("The Piper voice is missing and espeak-ng is unavailable")
        if not (shutil.which("pw-play") or shutil.which("aplay")):
            raise RuntimeError("Install pw-play or aplay for audio playback")
        self.pending = (text, config)
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._run())
