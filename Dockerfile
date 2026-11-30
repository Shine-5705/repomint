# Runs the RepoMint feature factory end to end (no Docker-in-Docker needed for generation).
#   docker build -t repomint .
#   docker run --rm -v "$PWD/out:/out" repomint            # all blueprints -> /out/tasks
#   docker run --rm -v "$PWD/out:/out" repomint --only range-step
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /repomint
COPY pyproject.toml README.md LICENSE ./
COPY repomint ./repomint
COPY scripts ./scripts
RUN pip install --no-cache-dir -e . && scripts/setup_click.sh /work/click 8.5.1
ENTRYPOINT ["python", "-u", "-m", "repomint", "factory", "--repo", "/work/click", "--base-ref", "8.5.1", "--out", "/out"]
