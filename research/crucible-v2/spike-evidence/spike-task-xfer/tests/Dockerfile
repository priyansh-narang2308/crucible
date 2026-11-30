FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git curl && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir pytest==8.3.3
COPY . /tests/
