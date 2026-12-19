from pathlib import Path

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

from scouting_search.application.embedder import Vector
from scouting_search.infrastructure.embedding_model import (
    MODEL_FILE,
    REPOSITORY,
    REVISION,
    TOKENIZER_FILE,
)

MAX_TOKENS = 512


class OnnxEmbedder:
    """Runs multilingual-e5-small on the CPU.

    Loading it takes about 0.5 GB of memory, so do it once per process.
    """

    name = f"{REPOSITORY}@{REVISION[:12]}/{MODEL_FILE}"

    def __init__(self, directory: Path) -> None:
        """Expects the files that embedding_model.download() put into the directory."""
        self._tokenizer = Tokenizer.from_file(str(directory / TOKENIZER_FILE))
        self._tokenizer.no_truncation()
        self._tokenizer.no_padding()
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        options.enable_cpu_mem_arena = False  # would keep the memory of the longest text
        self._session = onnxruntime.InferenceSession(
            str(directory / MODEL_FILE), options, providers=["CPUExecutionProvider"]
        )

    # The model was trained with these prefixes and is worse without them.

    def embed_query(self, text: str) -> Vector:
        tokens = self._tokenizer.encode(f"query: {text}").ids
        if len(tokens) > MAX_TOKENS:
            tokens = [*tokens[: MAX_TOKENS - 1], tokens[-1]]  # the last one marks the end
        return self._embed(tokens)

    def embed_passage(self, text: str) -> Vector:
        tokens = self._tokenizer.encode(f"passage: {text}").ids
        if len(tokens) > MAX_TOKENS:
            raise ValueError(f"The text has {len(tokens)} tokens, but the limit is {MAX_TOKENS}")
        return self._embed(tokens)

    def _embed(self, tokens: list[int]) -> Vector:
        ids = np.array([tokens], dtype=np.int64)
        (states,) = self._session.run(
            ["last_hidden_state"],
            {
                "input_ids": ids,
                "attention_mask": np.ones_like(ids),
                "token_type_ids": np.zeros_like(ids),
            },
        )
        mean = np.asarray(states, dtype=np.float32)[0].mean(axis=0)
        vector: list[float] = (mean / np.linalg.norm(mean)).tolist()
        return vector
