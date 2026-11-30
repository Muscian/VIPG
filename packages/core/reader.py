import unicodedata


def normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


class Deduplicator:
    def __init__(self) -> None:
        self.previous: bytes = b""
        self.text = ""

    def changed(self, sample: bytes) -> bool:
        if self.previous and len(self.previous) == len(sample):
            # Local changes matter even when the remainder of the ROI is static.
            if max(abs(a - b) for a, b in zip(sample, self.previous)) < 8:
                return False
        return True

    def observe(self, sample: bytes, text: str) -> bool:
        self.previous = sample
        normalized = normalize(text)
        fresh = bool(normalized) and normalized != self.text
        self.text = normalized
        return fresh
