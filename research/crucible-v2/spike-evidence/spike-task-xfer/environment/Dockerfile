FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY repo/ /app/
RUN git init -q && git add -A && git -c user.email=base@example.invalid -c user.name=base commit -qm base
