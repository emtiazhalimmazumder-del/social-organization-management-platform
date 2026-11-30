"""Finds every feature package inside app/features.

A feature package defines: ORDER, KEY, TITLE, DESCRIPTION, PAGE, router,
and the functions stats(db, user), activity(db, user) and seed(db).
Adding a new feature therefore needs no change in the shared code.
"""
import importlib
import pkgutil
from functools import lru_cache

from .. import features


@lru_cache
def load_features() -> tuple:
    modules = [
        importlib.import_module(f"{features.__name__}.{info.name}")
        for info in pkgutil.iter_modules(features.__path__)
        if info.ispkg
    ]
    return tuple(sorted(modules, key=lambda module: module.ORDER))
