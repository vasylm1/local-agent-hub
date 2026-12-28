FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py sources.example.json ./
COPY static ./static
COPY LICENSE ./
ENV HOME=/tmp SECRETS_DIR=/secrets SKILLS_DATA_DIR=/data \
    SKILLS_CLAUDE_DIR=/skills/claude SKILLS_CODEX_DIR=/skills/codex
EXPOSE 8000
# 0.0.0.0 is inside the container; docker-compose.yml publishes it on 127.0.0.1 only.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
