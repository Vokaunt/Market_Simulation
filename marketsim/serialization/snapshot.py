from __future__ import annotations
from dataclasses import asdict
from typing import Any, Dict
def snapshot_state(state: Any) -> Dict[str, Any]:
    """Very small stub to serialize state for debugging/replay later."""
    try:
        return {k: asdict(v) for k, v in state.accounts.items()}
    except Exception:
        return {}
