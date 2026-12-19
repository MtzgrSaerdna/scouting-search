from dataclasses import dataclass, field

from scouting_search.application.embedder import Vector


@dataclass
class FakeEmbedder:
    """Places texts about crossing and all other texts at a right angle."""

    name: str = "fake"
    queries: list[str] = field(default_factory=list)

    def embed_query(self, text: str) -> Vector:
        self.queries.append(text)
        return self.embed_passage(text)

    def embed_passage(self, text: str) -> Vector:
        return [1.0, 0.0] + [0.0] * 382 if "cross" in text else [0.0, 1.0] + [0.0] * 382
