"""Select classified pytest cases. Unit selection comes from the isolated project runner."""
from pathlib import Path
import json
import os
import pytest

ROOT = Path(__file__).resolve().parent
CATALOG = json.loads((ROOT / "tools/test-catalog.json").read_text(encoding="utf-8"))


def pytest_collection_modifyitems(config, items):
    features = set(json.loads(os.environ.get("QUANT_SELECTED_UNITS", "[]")))
    selected, omitted = [], []
    for item in items:
        module = Path(item.path).resolve().relative_to(ROOT).as_posix()
        cls = item.cls.__name__ + "::" if item.cls else ""
        name = cls + item.originalname
        bucket = CATALOG.get(module, {})
        if name in bucket.get("B", []) or name in bucket.get("C", []):
            wanted = not features
        elif name in bucket.get("A", []):
            feature = module.removesuffix(".py") + ("::" + item.cls.__name__ if item.cls else "")
            wanted = feature in features
        else:
            raise pytest.UsageError(f"Classify {module}::{name} in tools/test-catalog.json")
        (selected if wanted else omitted).append(item)
    items[:] = selected
    config.hook.pytest_deselected(items=omitted)
