"""
Reproducible random streams for NAJDA.

What: wraps numpy.random.Generator and splits independent streams by name.
Why: Chapter 5 requires seed control and, where useful, separate streams
     so a change in travel-time noise does not silently reshuffle patient types.
Course: Chapter 5 (random-number generation).

Example:
    rng = RandomStreams(seed=42)
    u = rng.uniform("travel")
    other = RandomStreams(seed=42)
    assert rng.uniform("travel") != rng.uniform("service")  # different streams
    assert other.uniform("travel") == RandomStreams(42).uniform("travel")
"""

from __future__ import annotations

import numpy as np


class RandomStreams:
    """Named NumPy generators derived from one experiment seed."""

    def __init__(self, seed: int) -> None:
        if seed < 0:
            raise ValueError("seed must be non-negative.")
        self.seed = seed
        self._master = np.random.default_rng(seed)
        self._streams: dict[str, np.random.Generator] = {}

    def stream(self, name: str) -> np.random.Generator:
        if name not in self._streams:
            # Spawn is preferred over sharing one global generator.
            child_seed = int(self._master.integers(0, 2**31 - 1))
            self._streams[name] = np.random.default_rng(child_seed)
        return self._streams[name]

    def uniform(self, name: str, low: float = 0.0, high: float = 1.0) -> float:
        return float(self.stream(name).uniform(low, high))
