# The digest fixes the exact image. To update it with the tag:
# docker buildx imagetools inspect python:3.14-slim
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

RUN useradd --system --create-home app
WORKDIR /app
RUN pip install --no-cache-dir uv==0.11.32

COPY pyproject.toml uv.lock README.md LICENSE ./
COPY unitedstats/ unitedstats/
# --locked fails if uv.lock does not match pyproject.toml.
RUN uv sync --locked --no-dev

USER app
EXPOSE 8000
ENV PYTHONUNBUFFERED=1 \
    UNITEDSTATS_TRANSPORT=http \
    UNITEDSTATS_HOST=0.0.0.0 \
    UNITEDSTATS_REQUIRE_AUTH=1

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s CMD [".venv/bin/python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + (os.environ.get('UNITEDSTATS_PORT') or '8000') + '/health', timeout=5)"]

CMD [".venv/bin/unitedstats-mcp"]
