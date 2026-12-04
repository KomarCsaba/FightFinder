"""Importing this package registers every adapter module in it (see base.REGISTRY)."""

import importlib
import pkgutil

for _m in pkgutil.iter_modules(__path__):
    importlib.import_module(f"{__name__}.{_m.name}")
