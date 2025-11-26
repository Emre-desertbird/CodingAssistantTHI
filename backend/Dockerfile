# Dockerfile for FastAPI + MCP project (Uvicorn only)

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

# Create non-root user
RUN useradd -m appuser
WORKDIR /app
USER appuser

# Install dependencies
COPY --chown=appuser:appuser requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt 

# Copy source code
COPY --chown=appuser:appuser . .

EXPOSE 3000

# Environment variable file path
ENV ENV_FILE=/app/password.env

# Start FastAPI directly with Uvicorn
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "3000"]

