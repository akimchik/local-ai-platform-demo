#!/usr/bin/env python3
"""HTTP server entrypoint for the local Platform MCP sidecar."""
from __future__ import annotations

import json
import os
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mcp_core import PlatformMCPService


def create_service_from_env() -> PlatformMCPService:
    base_dir = Path(__file__).resolve().parent
    seed_path = Path(os.environ.get("MCP_SEED_PATH", str(base_dir / "state" / "seed" / "catalog.json")))
    runtime_dir = Path(os.environ.get("MCP_RUNTIME_DIR", str(base_dir / "state" / "runtime")))
    workspace_root = Path(os.environ.get("MCP_WORKSPACE_ROOT", "/workspace"))
    auth_token = os.environ.get("PLATFORM_MCP_TOKEN", "local-demo-mcp-token")
    max_calls = int(os.environ.get("MCP_RATE_LIMIT_PER_MIN", "20"))
    return PlatformMCPService(
        seed_path=seed_path,
        runtime_dir=runtime_dir,
        workspace_root=workspace_root,
        auth_token=auth_token,
        max_calls_per_minute=max_calls,
    )


def make_handler(service: PlatformMCPService) -> type[BaseHTTPRequestHandler]:
    class MCPHandler(BaseHTTPRequestHandler):
        def _dispatch(self, method: str) -> None:
            try:
                length = int(self.headers.get("Content-Length", "0") or "0")
                body = self.rfile.read(length) if length > 0 else b""
                status, resp_headers, resp_body = service.handle_http_request(
                    method=method,
                    path=self.path,
                    headers=dict(self.headers.items()),
                    body=body,
                )
            except Exception as exc:  # pragma: no cover - defensive HTTP boundary
                traceback.print_exc()
                status = 500
                resp_headers = {"Content-Type": "application/json; charset=utf-8"}
                resp_body = json.dumps({"error": f"internal server error: {exc}"}).encode("utf-8")

            try:
                self.send_response(status)
                for key, val in resp_headers.items():
                    self.send_header(key, val)
                self.send_header("Content-Length", str(len(resp_body)))
                self.end_headers()
                if resp_body:
                    self.wfile.write(resp_body)
            except (BrokenPipeError, ConnectionResetError):
                return

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def do_DELETE(self) -> None:
            self._dispatch("DELETE")

        def log_message(self, format: str, *args: object) -> None:
            # Suppress noisy default stderr request logs; structured audit goes to calls.jsonl.
            return

    return MCPHandler


def main() -> None:
    host = os.environ.get("MCP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_PORT", "8080"))
    service = create_service_from_env()
    httpd = ThreadingHTTPServer((host, port), make_handler(service))
    print(f"platform-mcp listening on http://{host}:{port}/mcp", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
