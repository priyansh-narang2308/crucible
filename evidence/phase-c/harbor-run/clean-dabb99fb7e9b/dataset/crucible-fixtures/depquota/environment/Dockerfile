FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pytest==8.3.3
COPY requirements.crucible.txt /opt/crucible/requirements.crucible.txt
RUN pip install --no-cache-dir -r /opt/crucible/requirements.crucible.txt
COPY repo /opt/crucible/base
COPY repo /app
COPY export_patch.sh /opt/crucible/export_patch.sh
RUN chown -R root:root /opt/crucible && chmod -R a+rX,go-w /opt/crucible && chmod 0755 /opt/crucible/export_patch.sh \
 && cd /app && git init -q && git add -A && git -c user.email=b@b -c user.name=b commit -qm base
RUN useradd -m -u 1000 agent && chown -R agent:agent /app
WORKDIR /app
