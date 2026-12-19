FROM ghcr.io/astral-sh/uv:python3.13-trixie-slim AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

FROM python:3.13-slim-trixie AS model
# On its own, so that the download of 135 MB is repeated only when the model changes.
COPY src/scouting_search/infrastructure/embedding_model.py /
RUN python /embedding_model.py /model

FROM python:3.13-slim-trixie
RUN useradd --system app
COPY --from=model /model /app/embedding-model
ENV EMBEDDING_MODEL_DIRECTORY=/app/embedding-model
COPY --from=build /app/.venv /app/.venv
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
CMD ["sh", "-c", "scouting-search migrate && exec uvicorn --factory scouting_search.presentation.app:create_app --host 0.0.0.0 --port 8000"]
# Last, because it changes with every commit.
ARG APP_VERSION=development
ENV APP_VERSION=$APP_VERSION
