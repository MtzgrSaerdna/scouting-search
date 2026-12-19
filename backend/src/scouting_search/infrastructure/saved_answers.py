import hashlib
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from scouting_search.application.language_model import (
    Answer,
    InvalidAnswer,
    LanguageModel,
    Request,
    Usage,
)


class AnswerSavingLanguageModel:
    """Asks another language model, but never twice for the same thing.

    Each answer becomes a file of its own as soon as it arrives. It is found again by everything
    that influences it: the model, the instructions, the content, the structure and the length. An
    unusable answer is kept as well. Trying again until it works would make a model look better
    than it is.
    """

    def __init__(self, model: LanguageModel, directory: Path) -> None:
        self._model = model
        self._directory = directory

    @property
    def name(self) -> str:
        return self._model.name

    def highest_cost(self, request: Request[object]) -> Decimal:
        return self._model.highest_cost(request)

    def ask[T](self, request: Request[T]) -> Answer[T]:
        file = self._file(request)
        if file.exists():
            return _restore(json.loads(file.read_text(encoding="utf-8")), request)
        try:
            answer = self._model.ask(request)
        except InvalidAnswer as error:
            self._save(file, request, {"error": str(error)}, error.usage)
            raise
        value = TypeAdapter(request.answer).dump_python(answer.value, mode="json")
        self._save(file, request, {"answer": value}, answer.usage)
        return answer

    def _file(self, request: Request[Any]) -> Path:
        schema = TypeAdapter(request.answer).json_schema()
        influences = [request.instructions, request.content, schema, request.max_output_tokens]
        digest = hashlib.sha256(json.dumps(influences, sort_keys=True).encode()).hexdigest()
        return self._directory / self.name / f"{request.answer.__name__}-{digest[:16]}.json"

    def _save(
        self, file: Path, request: Request[Any], outcome: dict[str, Any], usage: Usage
    ) -> None:
        saved = {
            "about": "Answer of a language model to synthetic data. Not written by a scout.",
            "model": self.name,
            "content": request.content,
            **outcome,
            "usage": {
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cost_usd": str(usage.cost_usd),
            },
        }
        file.parent.mkdir(parents=True, exist_ok=True)
        # Renamed when complete, so that an interruption leaves no half of an answer behind.
        unfinished = file.with_suffix(".tmp")
        unfinished.write_text(
            json.dumps(saved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        unfinished.replace(file)


def _restore[T](saved: dict[str, Any], request: Request[T]) -> Answer[T]:
    usage = Usage(
        saved["usage"]["input_tokens"],
        saved["usage"]["output_tokens"],
        Decimal(saved["usage"]["cost_usd"]),
    )
    if "error" in saved:
        raise InvalidAnswer(saved["error"], usage)
    return Answer(TypeAdapter(request.answer).validate_python(saved["answer"]), usage)
