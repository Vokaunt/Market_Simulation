from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
@dataclass(frozen=True)
class SimTime:
    """Represents simulated time anchored to real datetime for clarity."""
    dt: datetime  # variable/type annotation
    def __lt__(self, other: "SimTime") -> bool:
        return self.dt < other.dt
    def __le__(self, other: "SimTime") -> bool:
        return self.dt <= other.dt
class Clock:
    """Simple discrete clock supporting fixed-step or event-driven progression.

    For this prototype, we use fixed-step minutes unless engine advances to event time.
    """
    def __init__(self, start: datetime, end: datetime, step: timedelta = timedelta(minutes=1)) -> None:
        self._start = SimTime(start)
        self._end = SimTime(end)
        self._step = step
        self._now = SimTime(start)
    @property
    def now(self) -> SimTime:
        return self._now
    @property
    def start(self) -> SimTime:
        return self._start
    @property
    def end(self) -> SimTime:
        return self._end
    def step(self, until: Optional[datetime] = None) -> SimTime:
        """Advance the clock by one step or up to a specific time not exceeding end."""
        if until is not None:
            target = min(until, self._end.dt)
            self._now = SimTime(target)
            return self._now
        nxt = self._now.dt + self._step
        if nxt > self._end.dt:
            nxt = self._end.dt
        self._now = SimTime(nxt)
        return self._now
    def done(self) -> bool:
        return self._now.dt >= self._end.dt
