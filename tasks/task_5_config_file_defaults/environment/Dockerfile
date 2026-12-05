# Task environment for "Configuration-file defaults (TOML/YAML/JSON) merged below CLI and env".
# Builds click at the pinned base commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 (tag 8.5.1).
FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# git: used by the oracle (git apply) and by the verifier (restoring tests).
# less: needed by the existing echo_via_pager tests.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git less ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Shallow-fetch exactly the base commit so no later upstream history is visible.
RUN git init -q /app \
    && git -C /app remote add origin https://github.com/pallets/click.git \
    && git -C /app fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && git -C /app checkout -q --detach FETCH_HEAD \
    && test "$(git -C /app rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" \
    && git -C /app config user.email "factory@dinotitans.invalid" \
    && git -C /app config user.name "Task Factory"

RUN pip install "flit_core==3.12.0" "pytest==9.2.0" \
    && pip install --no-build-isolation -e /app \
    && python -c "import click, sys; assert click.__file__.startswith('/app/src/'), click.__file__"
