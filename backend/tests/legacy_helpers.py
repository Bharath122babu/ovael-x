"""Shared opt-in helpers for tests that exercise the (disabled-by-default) legacy API."""
from __future__ import annotations

from dataclasses import replace

from adaptive_backend.config import Settings

LEGACY_API_KEY = "legacy-general-key-0123456789"
LEGACY_ADMIN_KEY = "legacy-admin-key-0123456789"
LEGACY_HEADERS = {"Authorization": f"Bearer {LEGACY_ADMIN_KEY}"}


def legacy_settings(settings: Settings, **overrides) -> Settings:
    values = {"enable_legacy_api": True, "api_key": LEGACY_API_KEY, "admin_api_key": LEGACY_ADMIN_KEY}
    values.update(overrides)
    return replace(settings, **values)
