"""Home Assistant test fixtures (pytest-homeassistant-custom-component).

This directory is deliberately not a Python package, so the offline
``unittest discover`` run skips it; run it with ``pytest tests/ha``.
"""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/spanet in every test."""
    yield
