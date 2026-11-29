# Runner image for Jest/Vitest tasks under `gauntlet run --sandbox docker`.
# Test runners come from the task's [link]ed node_modules, mounted read-only.
#   docker build -t gauntlet-runner:node -f docker/node.Dockerfile docker
FROM node:22-slim
ENV CI=1 NO_UPDATE_NOTIFIER=1
WORKDIR /work
