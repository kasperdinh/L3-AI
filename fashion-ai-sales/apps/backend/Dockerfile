FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/apps/backend

COPY fashion-ai-sales/apps/backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY fashion-ai-sales/agents /app/agents
COPY fashion-ai-sales/skills /app/skills
COPY fashion-ai-sales/docs /app/docs
COPY fashion-ai-sales/mcp_server /app/mcp_server
COPY fashion-ai-sales/apps/backend /app/apps/backend

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--app-dir", "apps/backend", "--host", "0.0.0.0", "--port", "8000"]
