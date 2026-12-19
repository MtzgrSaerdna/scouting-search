from hashlib import sha256
from math import sqrt
from pathlib import Path

import pytest

from scouting_search.application.embedder import Vector
from scouting_search.infrastructure.embedding_model import download
from scouting_search.infrastructure.onnx_embedder import OnnxEmbedder

CROSSES = "He crosses the ball from the left far more often than other full-backs."
SAVES = "The goalkeeper saves most shots on target and concedes few goals."


def similarity(one: Vector, other: Vector) -> float:
    return sum(a * b for a, b in zip(one, other, strict=True))


# German queries work less well: "Torwart, der viele Schüsse hält" is as close to the wrong passage
# as to the right one. Search is therefore meant to embed an English description of the style.
@pytest.mark.parametrize(
    ("query", "closest"),
    [
        ("full-back who delivers many crosses", CROSSES),
        ("Außenverteidiger, der viel flankt", CROSSES),
        ("reliable shot-stopper", SAVES),
    ],
)
def test_a_query_is_closest_to_the_passage_with_its_meaning(
    embedder: OnnxEmbedder, query: str, closest: str
) -> None:
    vector = embedder.embed_query(query)

    ranked = sorted(
        (CROSSES, SAVES), key=lambda text: -similarity(vector, embedder.embed_passage(text))
    )

    assert ranked[0] == closest


def test_vectors_have_384_dimensions_and_length_1(embedder: OnnxEmbedder) -> None:
    vector = embedder.embed_passage(CROSSES)

    assert len(vector) == 384
    assert sqrt(similarity(vector, vector)) == pytest.approx(1)


def test_a_passage_is_never_cut_off_silently(embedder: OnnxEmbedder) -> None:
    with pytest.raises(ValueError, match="tokens"):
        embedder.embed_passage(CROSSES * 50)

    assert len(embedder.embed_query(CROSSES * 50)) == 384


def test_only_files_with_the_right_checksum_are_kept(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "model").write_bytes(b"right")
    target = tmp_path / "target"
    checksums = {"model": sha256(b"right").hexdigest()}

    download(target, checksums, f"{source.as_uri()}/")
    assert (target / "model").read_bytes() == b"right"

    (source / "model").write_bytes(b"wrong")
    download(target, checksums, f"{source.as_uri()}/")  # present, so not fetched again
    (target / "model").write_bytes(b"damaged")
    with pytest.raises(ValueError, match="checksum"):
        download(target, checksums, f"{source.as_uri()}/")
