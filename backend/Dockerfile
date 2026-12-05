FROM python:3.12-slim

WORKDIR /app/backend
RUN pip install --no-cache-dir uv==0.9.28
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev
COPY backend/app ./app
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
