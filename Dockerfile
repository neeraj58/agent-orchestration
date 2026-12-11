# Shared image for all services: tool gateway, egress proxy, mock GitHub API.
FROM python:3.12-slim

WORKDIR /app

COPY sandbox/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY sandbox/ sandbox/
COPY tools/ tools/
