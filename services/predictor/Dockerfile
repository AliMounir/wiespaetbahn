# WieSpätBahn-API. Build-Kontext ist das Repo-Wurzelverzeichnis:
#   docker build -f services/predictor/Dockerfile -t wiespaetbahn-api .
# artifacts/ (Modell + serving.duckdb) muss vorher existieren: lokal per ml/build_serving.py, in CI aus dem Release.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    ARTIFACT_DIR=/srv/artifacts \
    PATH=/srv/.venv/bin:$PATH

# Nur die Laufzeit-Abhängigkeiten (DuckDB, NumPy, FastAPI). Das Modell wertet wsb.trees ohne LightGBM aus,
# deshalb braucht das Image weder OpenMP noch Polars.
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

WORKDIR /srv
# Erst nur die Abhängigkeiten (ändern sich selten → Docker-Cache), dann der eigene Code.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY ml/wsb ml/wsb
RUN uv sync --frozen --no-dev
COPY services/predictor/app app
COPY artifacts artifacts

# Nicht als root laufen. Der Container braucht nur Lesezugriff.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin api
USER 10001

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
