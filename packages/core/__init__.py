"""Platform-independent accessibility models and rules."""

from .models import (
    AccessibilityProfile,
    ScreenReaderConfig,
    ScreenRegion,
    VisualFilterConfig,
)
from .state import EventBus, ProfileStore, merge, valid_key

__all__ = [
    "AccessibilityProfile",
    "ScreenReaderConfig",
    "ScreenRegion",
    "VisualFilterConfig",
    "ProfileStore",
    "EventBus",
    "merge",
    "valid_key",
]
