from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
@dataclass
class Recorder:
    """Collects time-series snapshots during a simulation run.

    Stores a list of row dicts with flat columns for easy CSV export.
    """
    rows: List[Dict[str, Any]] = field(default_factory=list)
    def record(self, t: datetime, price: float, summary: Dict[str, Dict[str, float]], extras: Optional[Dict[str, Any]] = None) -> None:
        row: Dict[str, Any] = {"time": t.isoformat(), "price": float(price)}
        if extras:
            for k, v in extras.items():
                row[str(k)] = v
        for actor, stats in summary.items():
            row[f"{actor}:cash"] = stats.get("cash", 0.0)
            row[f"{actor}:pos"] = stats.get("position", 0.0)
            row[f"{actor}:equity"] = stats.get("equity", 0.0)
        self.rows.append(row)
    def to_csv(self, path: str) -> None:
        import csv
        if not self.rows:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["time", "price"])  # minimal header
            return
        all_keys: List[str] = []
        for row in self.rows:
            for k in row.keys():
                if k not in all_keys:
                    all_keys.append(k)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=all_keys)
            writer.writeheader()
            for row in self.rows:
                writer.writerow(row)
