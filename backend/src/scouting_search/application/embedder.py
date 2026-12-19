from collections.abc import Sequence
from typing import Protocol

type Vector = Sequence[float]


class Embedder(Protocol):
    """Turns texts into vectors of length 1 that are close to each other if the meaning is."""

    @property
    def name(self) -> str:
        """Identifies the exact model. Vectors of different models cannot be compared."""
        ...

    def embed_query(self, text: str) -> Vector:
        """For a description of what is searched for. The end of a very long one is ignored."""
        ...

    def embed_passage(self, text: str) -> Vector:
        """For a text that is searched. Raises ValueError if it is too long for the model."""
        ...
