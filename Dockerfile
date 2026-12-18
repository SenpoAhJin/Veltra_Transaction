FROM python:3.12-slim AS dependencies
WORKDIR /build
COPY requirements.lock.txt .
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.lock.txt

FROM python:3.12-slim
ARG VELTRA_BUILD_REVISION=unknown
ENV VELTRA_BUILD_REVISION=${VELTRA_BUILD_REVISION}
LABEL org.opencontainers.image.revision=${VELTRA_BUILD_REVISION}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 VELTRA_ENV=staging VELTRA_LIVE_PROCESSING=false
ENV PATH="/opt/venv/bin:$PATH"
COPY --from=dependencies /opt/venv /opt/venv
WORKDIR /app
COPY backend backend
COPY veltra veltra
COPY migrations migrations
COPY alembic.ini setup.py ./
RUN pip install --no-deps . && useradd --uid 10001 --create-home veltra && mkdir /state && chown veltra:veltra /state && chmod 700 /state
USER veltra
CMD ["python", "-m", "uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
