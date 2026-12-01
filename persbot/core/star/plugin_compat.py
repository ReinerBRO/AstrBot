"""Compatibility shims for plugins written against the AstrBot package name."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType


def install_astrbot_compat() -> None:
    """Expose the Persbot runtime under the historical ``astrbot`` name.

    The v5 runtime uses ``persbot`` as its package name, while existing
    plugins commonly import ``astrbot.api``. Registering the alias before
    plugin discovery keeps those plugins source-compatible with v5.
    """
    if "astrbot" in sys.modules:
        return

    persbot = importlib.import_module("persbot")
    api = importlib.import_module("persbot.api")

    # AstrBotConfig was renamed during the package migration.
    api.AstrBotConfig = api.PersbotConfig

    compatibility = ModuleType(
        "astrbot",
        "Compatibility package for AstrBot plugins running on Persbot.",
    )
    compatibility.__file__ = persbot.__file__
    compatibility.__package__ = "astrbot"
    compatibility.__path__ = [
        str(Path(persbot.__file__).resolve().parent),
    ]
    compatibility.__persbot_compat__ = True
    compatibility.logger = persbot.logger

    sys.modules["astrbot"] = compatibility
    sys.modules["astrbot.api"] = api

    # Reuse already-loaded core modules to avoid duplicate registries when a
    # legacy plugin imports an internal AstrBot path.
    for module_name, module in list(sys.modules.items()):
        if module_name == "persbot" or module_name.startswith("persbot."):
            alias = "astrbot" + module_name[len("persbot") :]
            sys.modules.setdefault(alias, module)
