# Crucible Workbench + Live Lab (read-only evidence browser that runs hidden tests live)
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# pallets/click 8.5.1 at the pinned commit, used as the base for every Live Lab run
ARG CLICK_COMMIT=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
RUN git init -q /opt/click \
    && git -C /opt/click fetch -q --depth 1 https://github.com/pallets/click.git ${CLICK_COMMIT} \
    && git -C /opt/click checkout -q --detach FETCH_HEAD \
    && test "$(git -C /opt/click rev-parse HEAD)" = "${CLICK_COMMIT}" \
    && rm -rf /opt/click/.git

WORKDIR /srv/crucible
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir "pyyaml>=6.0.2" "fastapi>=0.115.0" "jinja2>=3.1.4" "uvicorn>=0.30.0" "pytest==8.3.3"
COPY factory ./factory
COPY evidence ./evidence
COPY ui/src/data/evidence.json ./ui/src/data/evidence.json

ENV PYTHONPATH=/srv/crucible/src \
    PYTHONDONTWRITEBYTECODE=1 \
    CRUCIBLE_CLICK_BASE=/opt/click \
    PORT=7860

RUN useradd --create-home --uid 1000 app
USER app
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health')"
CMD ["sh", "-c", "exec uvicorn crucible.server:create_app --factory --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
