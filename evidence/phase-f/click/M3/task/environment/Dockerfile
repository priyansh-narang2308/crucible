FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates less && rm -rf /var/lib/apt/lists/*
# pallets/click at 8.5.1 = cf19179e8e2fd54c601378cec9e0d21bb12b6fb1; history and remote are not kept
WORKDIR /app
RUN git init -q /app && git -C /app fetch -q --depth 1 https://github.com/pallets/click.git cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 && git -C /app checkout -q --detach FETCH_HEAD && test "$(git -C /app rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
COPY requirements.txt /opt/task/requirements.txt
RUN pip install --no-cache-dir -r /opt/task/requirements.txt && pip install --no-cache-dir --no-deps -e /app
ENV PYTHONDONTWRITEBYTECODE=1
