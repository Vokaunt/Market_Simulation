from __future__ import annotations
import random
from dataclasses import dataclass
@dataclass
class RNG:
    seed: int  # variable/type annotation
    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)
    def normal(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        return self._rng.gauss(mu, sigma)
    def uniform(self, a: float = 0.0, b: float = 1.0) -> float:
        return self._rng.uniform(a, b)
    def choice(self, seq):
        return self._rng.choice(seq)
