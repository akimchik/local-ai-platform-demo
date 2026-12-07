FROM python:3.12-alpine

RUN adduser -D -u 10001 mcpuser

WORKDIR /app
COPY mcp_core.py server.py ./
COPY state/seed ./state/seed

RUN mkdir -p /app/state/runtime && chown -R mcpuser:mcpuser /app
USER mcpuser

EXPOSE 8080
CMD ["python3", "server.py"]
