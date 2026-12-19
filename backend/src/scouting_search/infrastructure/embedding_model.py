"""Downloads the pinned files of the embedding model: python embedding_model.py <directory>

The Dockerfile runs this file on its own, so it uses nothing but the standard library.
"""

import sys
import time
from collections.abc import Mapping
from hashlib import file_digest
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

REPOSITORY = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
MODEL_FILE = "onnx/model_qint8_avx512_vnni.onnx"
"""With weights of 8 bits. It also runs on processors without the instructions in its name."""
TOKENIZER_FILE = "tokenizer.json"
CHECKSUMS = {
    MODEL_FILE: "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
    TOKENIZER_FILE: "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
}
SOURCE = f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/"


def download(
    directory: Path, checksums: Mapping[str, str] = CHECKSUMS, source: str = SOURCE
) -> None:
    """Fetches what is missing. Only files with the right checksum end up in the directory."""
    for name, checksum in checksums.items():
        target = directory / name
        if target.exists() and _sha256(target) == checksum:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".partial")
        _fetch(source + name, partial)
        if (actual := _sha256(partial)) != checksum:
            partial.unlink()
            raise ValueError(f"{name} has the checksum {actual} instead of {checksum}")
        partial.replace(target)


def _fetch(url: str, target: Path, attempts: int = 3) -> None:
    for attempt in range(1, attempts + 1):
        try:
            with urlopen(url, timeout=60) as response, target.open("wb") as file:
                while chunk := response.read(1 << 20):
                    file.write(chunk)
            return
        except (URLError, TimeoutError, ConnectionError):
            if attempt == attempts:
                raise
            time.sleep(2 * attempt)


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


if __name__ == "__main__":
    download(Path(sys.argv[1]))
