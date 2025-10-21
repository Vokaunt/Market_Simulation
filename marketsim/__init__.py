"""MarketSim: a minimal, event-driven market simulation prototype.

This package provides a small, runnable skeleton aligned with the project blueprint.
It focuses on:
- Deterministic seeds
- Simple event loop and clock
- A synthetic macro feed
- One venue with immediate market order execution
- One retail actor with a threshold strategy

Roadmap/TODOs are documented in README.md and inline comments.
"""
__all__ = [
    "core",
    "interfaces",
    "actors",
    "venues",
    "data",
    "serialization",
    "utils",
]
