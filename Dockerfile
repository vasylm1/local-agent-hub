FROM python:3.15-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY local_agent_hub ./local_agent_hub
COPY LICENSE ./
ENV HOME=/tmp SECRETS_HOST=0.0.0.0 PORT=8000 SECRETS_DIR=/secrets SKILLS_DATA_DIR=/data \
    SKILLS_TOOLS=claude,codex SKILLS_CLAUDE_DIR=/skills/claude SKILLS_CODEX_DIR=/skills/codex
EXPOSE 8000
# 0.0.0.0 is inside the container; docker-compose.yml publishes it on 127.0.0.1 only.
ENTRYPOINT ["python", "-m", "local_agent_hub"]
