"""Download verified ONNX models and their pinned upstream licence cards."""

import hashlib
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

REV = "7d1912925c997866f80a3948d2122926c87a6058"
VOICES = [
    (
        "es_ES",
        "davefx",
        "d2c9224e122321aac3c33343957fff4d0f465226cb74c66b0f520ca3f8c0dd07",
        "7d82d069eccca0f87963bd23c33166fe1ef6d24a6b231543931bfe692397f256",
    ),
    (
        "en_US",
        "lessac",
        "5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f",
        "efe19c417bed055f2d69908248c6ba650fa135bc868b0e6abb3da181dab690a0",
    ),
]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url: str, path: Path, expected: str | None) -> None:
    if path.exists() and (expected is None or digest(path) == expected):
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                shutil.copyfileobj(response, stream)
            stream.close()
            if expected and digest(tmp) != expected:
                raise ValueError(f"SHA-256 incorrecto: {path.name}")
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def main() -> None:
    data = Path(sys.argv[1])
    dest = data / "voices"
    dest.mkdir(parents=True, exist_ok=True)
    latin = data / "ocr/latin.onnx"
    latin.parent.mkdir(parents=True, exist_ok=True)
    fetch(
        "https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/PP-OCRv4/rec/latin_PP-OCRv3_rec_mobile.onnx",
        latin,
        "e9d7a33667e8aaa702862975186adf2012e3f390cc0f9422865957125f8071cf",
    )
    for locale, name, model_hash, config_hash in VOICES:
        base = f"https://huggingface.co/rhasspy/piper-voices/resolve/{REV}/{locale[:2]}/{locale}/{name}/medium"
        model = f"{locale}-{name}-medium.onnx"
        fetch(f"{base}/MODEL_CARD", dest / f"{locale}-{name}-MODEL_CARD.txt", None)
        for suffix, expected in [("", model_hash), (".json", config_hash)]:
            fetch(f"{base}/{model}{suffix}", dest / (model + suffix), expected)


if __name__ == "__main__":
    main()
