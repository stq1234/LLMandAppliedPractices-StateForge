ARG BASE_IMAGE=node:24.22.3-bookworm-slim
FROM ${BASE_IMAGE}
USER root
RUN if ! command -v python3 >/dev/null || ! command -v git >/dev/null; then apt-get update && apt-get install -y --no-install-recommends python3 git ca-certificates && rm -rf /var/lib/apt/lists/*; fi
COPY downloads/node-v24.22.3-linux-x64.tar.xz /tmp/node.tar.xz
RUN python3 -m tarfile -e /tmp/node.tar.xz /opt && rm /tmp/node.tar.xz
ENV PATH="/opt/node-v24.22.3-linux-x64/bin:${PATH}"
COPY downloads/deepseek-ai-dsh-0.2.3-alpha.2.tgz /tmp/packages/dsh.tgz
COPY downloads/anthropic-claude-code-2.1.330.tgz /tmp/packages/claude.tgz
COPY downloads/anthropic-claude-code-linux-x64-2.1.330.tgz /tmp/packages/claude-linux-x64.tgz
RUN npm install --global --ignore-scripts /tmp/packages/claude-linux-x64.tgz /tmp/packages/claude.tgz /tmp/packages/dsh.tgz && npm cache clean --force && rm -rf /tmp/packages
COPY downloads/pi-coding-agent-1.6.0.tgz /tmp/packages/pi.tgz
COPY downloads/openclaw-2026.11.7.tgz /tmp/packages/openclaw.tgz
RUN npm install --global --ignore-scripts /tmp/packages/pi.tgz /tmp/packages/openclaw.tgz && npm cache clean --force && rm -rf /tmp/packages
RUN node /opt/node-v24.22.3-linux-x64/lib/node_modules/@anthropic-ai/claude-code/install.cjs && node /opt/node-v24.22.3-linux-x64/lib/node_modules/@deepseek-ai/dsh/node_modules/@deepseek-ai/dsh-subprocess-local/scripts/ensure-spawn-helper.mjs
RUN node /opt/node-v24.22.3-linux-x64/lib/node_modules/openclaw/scripts/postinstall-bundled-plugins.mjs
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT []
CMD ["/bin/bash"]
