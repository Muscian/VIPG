import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from visiondeck_core import EventBus, ProfileStore, ScreenRegion, VisualFilterConfig
from visiondeck_core.models import MAX_FILTERS
from visiondeck_core.reader import Deduplicator


def test_game_inheritance_survives_restart(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    store.update("global", {"reader": {"language": "en"}})
    store.update("steam-42", {"reader": {"rate": 1.25}})
    store.update("global", {"reader": {"interval_ms": 500}})
    restored = ProfileStore(tmp_path).get("steam-42").reader
    assert (restored.rate, restored.language, restored.interval_ms) == (1.25, "en", 500)
    assert (
        "language" not in json.loads((tmp_path / "steam-42.json").read_text())["reader"]
    )


def test_rejects_global_that_would_break_child(tmp_path: Path) -> None:
    store = ProfileStore(tmp_path)
    store.update("global", {"reader": {"roi": {"x": 0.0, "width": 0.5}}})
    store.update("exe-demo", {"reader": {"roi": {"x": 0.4}}})
    before = (tmp_path / "global.json").read_bytes()
    with pytest.raises(ValidationError):
        store.update("global", {"reader": {"roi": {"width": 0.8}}})
    assert (tmp_path / "global.json").read_bytes() == before


@pytest.mark.parametrize(
    "fields",
    [
        {"width": 0},
        {"x": -1},
        {"y": 0.8, "height": 0.4},
        {"height": float("nan")},
        {"extra": 2},
    ],
)
def test_reject_invalid_region(fields: dict) -> None:
    with pytest.raises(ValidationError):
        ScreenRegion(**fields)


def test_tiny_roi_and_path_and_version(tmp_path: Path) -> None:
    assert ScreenRegion(x=0.999, y=0.999, width=0.001, height=0.001).pixels(10, 10) == (
        9,
        9,
        10,
        10,
    )
    store = ProfileStore(tmp_path)
    with pytest.raises(ValueError):
        store.update("../escape", {})
    with pytest.raises(ValueError):
        store.update("global", {"schema_version": 2})


def test_deduplicates_pixels_and_normalizes_text() -> None:
    d = Deduplicator()
    assert d.changed(b"\x10") and d.observe(b"\x10", "  Pause ")
    assert not d.changed(b"\x12")
    assert d.changed(b"\x30") and not d.observe(b"\x30", "PAUSE")
    assert not d.observe(b"\x00", "")
    assert d.observe(b"\x10", "Pause")


def test_event_bus_keeps_latest() -> None:
    bus = EventBus()
    q = bus.subscribe()
    bus.emit({"n": 1})
    bus.emit({"n": 2})
    assert q.get_nowait() == {"n": 2}
    bus.unsubscribe(q)
    assert not bus.clients


@pytest.mark.parametrize("filters", [
    [{"kind": "tone", "preserve_low": 0.7, "preserve_high": 0.6}],
    [{"kind": "edge", "radius": 1.5}],
    [{"kind": "glare", "softness": 0}],
    [{"kind": "edge", "region": {"x": 0.9, "width": 0.2}}],
    [{"kind": "edge"}] * (MAX_FILTERS + 1),
])
def test_invalid_filter_settings_are_rejected(filters):
    with pytest.raises(ValidationError):
        VisualFilterConfig(filters=filters)


def test_overlapping_repeated_filters_keep_order_and_override_as_a_list(tmp_path):
    store = ProfileStore(tmp_path)
    store.update("global", {"visual": {"contrast": 1.4, "filters": [{"kind": "glare"}]}})
    filters = [
        {"kind": "tone"},
        {"kind": "edge", "region": {"x": 0.2, "width": 0.3}},
        {"kind": "edge", "kernel": "laplacian", "region": {"x": 0.75, "width": 0.25}},
    ]
    saved = store.update("steam-42", {"visual": {"filters": filters}})
    assert saved.visual.contrast == 1.4
    assert [entry.kind for entry in saved.visual.filters] == ["tone", "edge", "edge"]
    assert ProfileStore(tmp_path).get("steam-42") == saved
    assert store.update("steam-42", {"visual": {"filters": []}}).visual.filters == []
