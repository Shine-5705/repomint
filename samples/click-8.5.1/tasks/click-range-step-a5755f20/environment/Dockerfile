# python:3.12-slim pinned by digest for reproducible builds
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends git patch && rm -rf /var/lib/apt/lists/*

# Repository at the verified baseline commit (all existing tests pass here).
RUN git clone https://github.com/pallets/click.git /app && cd /app && git checkout --detach cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 && git log -1 --format=%H
WORKDIR /app
RUN pip install -e . "pytest==9.2.0"
# The coding agent works as an unprivileged user that owns the checkout.
RUN useradd --create-home --uid 1000 agent && chown -R agent:agent /app
