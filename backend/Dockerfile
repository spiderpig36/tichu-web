FROM python:3.12-slim

WORKDIR /workspace

RUN pip install --no-cache-dir uv

COPY tichu /workspace/tichu
COPY tichu-web/backend/pyproject.toml /workspace/tichu-web/backend/pyproject.toml
COPY tichu-web/backend/app /workspace/tichu-web/backend/app

WORKDIR /workspace/tichu-web/backend
RUN uv sync

ARG TICHU_PUBLIC_BASE_URL=http://localhost:8000
ARG TICHU_JWT_SECRET=change-me-in-production

ENV PYTHONUNBUFFERED=1
ENV TICHU_PUBLIC_BASE_URL=${TICHU_PUBLIC_BASE_URL}
ENV TICHU_JWT_SECRET=${TICHU_JWT_SECRET}

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
