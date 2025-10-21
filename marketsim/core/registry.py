import importlib
from typing import Any
def load_class(path: str) -> Any:
    """Load a class from a full import path, e.g., 'pkg.module.Class'."""
    if not isinstance(path, str) or "." not in path:
        raise ValueError(f"Invalid class path: {path}")
    mod_name, cls_name = path.rsplit(".", 1)
    module = importlib.import_module(mod_name)
    try:
        return getattr(module, cls_name)
    except AttributeError as e:
        raise ImportError(f"Class '{cls_name}' not found in module '{mod_name}'") from e
