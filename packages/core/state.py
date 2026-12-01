import asyncio
import json
import os
import re
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any
from uuid import uuid4

from .models import AccessibilityProfile, ProfileCarousel, SavedVisualProfile, VisualFilterConfig


def merge(base: dict, patch: dict) -> dict:
    result = deepcopy(base)
    for key, value in patch.items():
        result[key] = (
            merge(result[key], value)
            if isinstance(value, dict) and isinstance(result.get(key), dict)
            else deepcopy(value)
        )
    return result


def valid_key(key: str) -> str:
    if not isinstance(key, str) or not re.fullmatch(
        r"global|steam-[0-9]{1,20}|exe-[a-zA-Z0-9_. +()-]{1,120}", key
    ):
        raise ValueError("Invalid profile ID")
    return key


def atomic_write(path: Path, data: bytes, *, durable: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            if durable:
                stream.flush()
                os.fsync(stream.fileno())
            stream.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


class ProfileStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _read(self, key: str) -> dict:
        path = self.root / (valid_key(key) + ".json")
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text())
            if not isinstance(data, dict):
                raise ValueError("Expected an object")
            return data
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc

    def get(self, key: str) -> AccessibilityProfile:
        data = merge(AccessibilityProfile().model_dump(), self._read("global"))
        if key != "global":
            data = merge(data, self._read(key))
        return AccessibilityProfile.model_validate(data)

    def update(self, key: str, patch: dict) -> AccessibilityProfile:
        changes = merge(self._read(key), patch)
        changes.setdefault("schema_version", 1)
        base = AccessibilityProfile() if key == "global" else self.get("global")
        result = AccessibilityProfile.model_validate(merge(base.model_dump(), changes))
        if key == "global":
            for path in self.root.glob("*.json"):
                if path.stem != key:
                    AccessibilityProfile.model_validate(
                        merge(result.model_dump(), self._read(path.stem))
                    )
        atomic_write(
            self.root / (key + ".json"),
            json.dumps(changes, ensure_ascii=False, indent=2).encode(),
        )
        return result

    def library(self) -> dict[str, SavedVisualProfile]:
        return {
            path.stem: SavedVisualProfile.model_validate_json(path.read_bytes())
            for path in sorted((self.root / "library").glob("*.json"))
            if re.fullmatch(r"[0-9a-f]{32}", path.stem)
        }

    def save(self, name: str, visual: VisualFilterConfig) -> tuple[str, SavedVisualProfile]:
        profile = SavedVisualProfile(name=name, visual=visual)
        identifier = uuid4().hex
        atomic_write(self.root / "library" / f"{identifier}.json", profile.model_dump_json(indent=2).encode())
        return identifier, profile

    def carousel(self, key: str) -> list[str]:
        path = self.root / "carousels" / (valid_key(key) + ".json")
        try:
            return ProfileCarousel.model_validate_json(path.read_bytes()).members
        except FileNotFoundError:
            return []

    def set_carousel(self, key: str, members: list[str]) -> None:
        carousel = ProfileCarousel(members=members)
        path = self.root / "carousels" / (valid_key(key) + ".json")
        atomic_write(path, carousel.model_dump_json(indent=2).encode())


class EventBus:
    def __init__(self) -> None:
        self.clients: set[asyncio.Queue[dict]] = set()

    def subscribe(self) -> asyncio.Queue[dict]:
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=1)
        self.clients.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict]) -> None:
        self.clients.discard(queue)

    def emit(self, event: dict[str, Any]) -> None:
        for queue in self.clients:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(event)
