"""
Reproducible, independent random streams for NAJDA.

Each named stream is derived from the experiment seed and its stable name.
Creating another stream, or requesting streams in a different order, therefore
does not change the sequence produced by an existing stream.
"""

from __future__ import annotations

import hashlib

import numpy as np


class RandomStreams:
    """Create deterministic NumPy generators with stable names."""

    def __init__(self, seed: int) -> None:
        # Match the simulation configuration rule: seeds are non-negative integers.
        if (
            isinstance(seed, (bool, np.bool_))
            or not isinstance(seed, (int, np.integer))
            or seed < 0
        ):
            raise ValueError("seed must be a non-negative integer.")

        self.seed = int(seed)
        self._streams: dict[str, np.random.Generator] = {}

    def stream(self, name: str) -> np.random.Generator:
        """Return the persistent random generator assigned to a stream name."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("stream name must be non-empty text.")

        if name not in self._streams:
            # Use a stable digest instead of Python's randomized hash().
            # The digest becomes the SeedSequence spawn key, so stream identity
            # does not depend on which other stream was requested first.
            name_digest = hashlib.blake2b(
                name.encode("utf-8"),
                digest_size=16,
                person=b"NAJDA-RNG-v1",
            ).digest()
            spawn_key = tuple(
                int(word)
                for word in np.frombuffer(name_digest, dtype="<u4")
            )

            stream_seed = np.random.SeedSequence(
                entropy=self.seed,
                spawn_key=spawn_key,
            )
            self._streams[name] = np.random.default_rng(stream_seed)

        return self._streams[name]

    def uniform(self, name: str, low: float = 0.0, high: float = 1.0) -> float:
        """Draw one uniform variate from the named stream."""
        return float(self.stream(name).uniform(low, high))
