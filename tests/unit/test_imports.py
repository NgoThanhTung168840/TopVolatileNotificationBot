"""D0 UT 01: imports must not perform network activity."""

from __future__ import annotations

import importlib
import socket
from types import ModuleType

import pytest


def test_application_imports_have_no_network_side_effects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def reject_network(*args: object, **kwargs: object) -> None:
        del args, kwargs
        raise AssertionError("network access during import")

    monkeypatch.setattr(socket.socket, "connect", reject_network)

    modules: list[ModuleType] = [
        importlib.import_module("app"),
        importlib.import_module("app.config"),
        importlib.import_module("app.exceptions"),
        importlib.import_module("app.main"),
    ]

    assert all(module.__name__.startswith("app") for module in modules)
