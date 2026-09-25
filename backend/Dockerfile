FROM python:3.12-slim

WORKDIR /workspace
RUN pip install --no-cache-dir uv==0.9.28
COPY tichu /workspace/tichu
COPY tichu-web/backend/pyproject.toml tichu-web/backend/uv.lock /workspace/tichu-web/backend/
COPY tichu-web/backend/app /workspace/tichu-web/backend/app
WORKDIR /workspace/tichu-web/backend
RUN uv sync --locked --no-dev
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
