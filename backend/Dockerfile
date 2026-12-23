FROM python:3.11-slim

WORKDIR /app/backend

COPY backend/pyproject.toml backend/README.md ./
COPY backend/src ./src
COPY backend/examples ./examples

RUN python -m pip install --no-cache-dir ".[api]"

EXPOSE 8000

CMD ["agentstatebench-api", "--host", "0.0.0.0", "--port", "8000"]
