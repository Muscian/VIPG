"""Persistent, private synthesizer subprocess. Frames are size-prefixed WAVs."""

import io
import json
import struct
import sys
import wave
from pathlib import Path

from piper import PiperVoice, SynthesisConfig


def main() -> None:
    model_dir = Path(sys.argv[1])
    voice: PiperVoice | None = None
    current = ""
    for line in sys.stdin.buffer:
        request = json.loads(line)
        model = request["model"]
        if voice is None or current != model:
            voice = PiperVoice.load(model_dir / model)
            current = model
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            voice.synthesize_wav(
                request["text"],
                wav,
                syn_config=SynthesisConfig(length_scale=1 / request["rate"]),
            )
        payload = buffer.getvalue()
        sys.stdout.buffer.write(struct.pack("!I", len(payload)) + payload)
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
