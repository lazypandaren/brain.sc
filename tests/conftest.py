"""Shared pytest fixtures — keep tests off the real ~/.config/brain."""

from __future__ import annotations

import pytest

from brain.session import lock


@pytest.fixture(autouse=True)
def _isolate_brain_config(tmp_path_factory, monkeypatch):
    """Every test gets a private BRAIN_CONFIG_DIR so init/set-root cannot clobber user config."""
    d = tmp_path_factory.mktemp("brain-cfg")
    monkeypatch.setenv("BRAIN_CONFIG_DIR", str(d))
    lock()
    yield d
    lock()
