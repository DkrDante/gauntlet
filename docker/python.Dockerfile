# Runner image for pytest tasks under `gauntlet run --sandbox docker`.
#   docker build -t gauntlet-runner:python -f docker/python.Dockerfile docker
FROM python:3.12-slim
RUN pip install --no-cache-dir "pytest>=8" \
 && useradd --create-home --uid 10001 runner
ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /work
