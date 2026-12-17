FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 VELTRA_ENV=staging VELTRA_LIVE_PROCESSING=false
WORKDIR /app
COPY requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY backend backend
COPY veltra veltra
COPY migrations migrations
COPY alembic.ini setup.py ./
RUN pip install --no-deps . && useradd --uid 10001 --create-home veltra && mkdir /state && chown veltra:veltra /state
USER veltra
CMD ["python", "-m", "uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
