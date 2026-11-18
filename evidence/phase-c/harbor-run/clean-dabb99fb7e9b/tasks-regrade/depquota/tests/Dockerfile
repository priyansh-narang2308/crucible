FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pytest==8.3.3
COPY requirements.crucible.txt /opt/crucible/requirements.crucible.txt
RUN pip install --no-cache-dir -r /opt/crucible/requirements.crucible.txt
COPY . /tests/
RUN chown -R root:root /tests && chmod -R a+rX,go-w /tests \
 && chmod 0600 /tests/hidden/expected.json && chmod 0755 /tests/test.sh \
 && rm -f /tests/Dockerfile
ENV CRUCIBLE_LAYER_TIMEOUT=60
