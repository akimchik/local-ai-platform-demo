#!/usr/bin/env python3
"""Zero-dependency Python 3 Platform MCP service core (On-Premise Option A).

Implements Streamable HTTP JSON-RPC 2.0 endpoints (/mcp), readiness (/health),
and immutable audit retrieval (/audit) in pure stdlib so all protocol, security,
rate-limit, and policy validation tests run deterministically in-process without
binding loopback sockets.
"""
from __future__ import annotations

import hmac
import json
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


SUPPORTED_PROTOCOLS = {"2024-11-05", "2025-03-26"}
DEFAULT_PROTOCOL = "2025-03-26"
VALID_ENVS = {"dev", "test", "prod"}
ALLOWED_KINDS = {"ansible", "k8s-tenant", "k8s-app"}


def _utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _json_response(
    status: int,
    payload: Any,
    extra_headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if extra_headers:
        headers.update(extra_headers)
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return status, headers, body


def _text_tool_result(data: Any, is_error: bool = False) -> dict[str, Any]:
    text = data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False)
    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def _check_naming(name: str) -> list[str]:
    violations: list[str] = []
    if not name:
        return ["missing resource/metadata name"]
    if any(ch.isupper() for ch in name):
        violations.append(f"name '{name}' contains uppercase characters; use lowercase")
    if "_" in name:
        violations.append(f"name '{name}' contains underscores; use hyphens (<team>-<env>-<name>)")
    parts = name.split("-")
    if len(parts) < 3 or any(not p for p in parts):
        violations.append(f"name '{name}' does not match <team>-<env>-<name>")
    elif parts[1] not in VALID_ENVS:
        violations.append(
            f"name '{name}' environment segment '{parts[1]}' must be one of dev, test, prod"
        )
    return violations


def validate_ansible_content(text: str) -> list[str]:
    """Validate on-premise Ansible playbook YAML against standards/platform-standards.md."""
    violations: list[str] = []
    for key in ("owner", "costcenter", "env"):
        if not re.search(rf"^[ \t]*{key}\s*:\s*\S+", text, re.MULTILINE):
            violations.append(f"missing required governance metadata: {key}")

    res_match = re.search(
        r"^[ \t]*resource_name\s*:\s*['\"]?([a-zA-Z0-9._-]+)['\"]?", text, re.MULTILINE
    )
    violations.extend(_check_naming(res_match.group(1) if res_match else ""))

    hosts_match = re.search(r"^[ \t]*(?:-\s*)?hosts\s*:\s*(.+)$", text, re.MULTILINE)
    if not hosts_match:
        violations.append("missing hosts declaration in playbook")
    else:
        raw_hosts = hosts_match.group(1).strip().strip("'\"")
        if raw_hosts in {"*", "all"}:
            violations.append(f"hosts '{raw_hosts}' is overly broad; target an explicit inventory group")

    if not re.search(r"^[ \t]*become\s*:\s*false\b", text, re.MULTILINE | re.IGNORECASE):
        violations.append("play-level become: false is required (escalate per-task only)")

    if re.search(r"chmod\s+666\b", text):
        violations.append("forbidden chmod 666 permission weakening detected")

    if re.search(r"validate_certs\s*:\s*false|verify_ssl\s*:\s*false|insecure\s*:\s*true", text, re.IGNORECASE):
        violations.append("insecure TLS bypass flag detected (validate_certs/verify_ssl/insecure)")

    if re.search(r"\bansible_(os_family|distribution|default_ipv4|user_id)\b", text):
        violations.append("deprecated top-level ansible_* fact detected; use ansible_facts['...']")

    lines = text.splitlines()
    for idx, line in enumerate(lines):
        if re.search(r"^[ \t]*(?:ansible\.builtin\.)?(shell|command)\s*:", line):
            block = "\n".join(lines[idx : idx + 6])
            if "changed_when:" not in block and "creates:" not in block and "removes:" not in block:
                violations.append(
                    "shell/command task must declare explicit changed_when, creates, or removes"
                )

    return violations


def validate_k8s_tenant_content(text: str) -> list[str]:
    """Validate Kubernetes multi-tenant isolation manifests (Namespace + ResourceQuota + NetworkPolicy)."""
    violations: list[str] = []
    for label in ("owner", "costcenter", "env"):
        if not re.search(rf"^[ \t]*{label}\s*:\s*\S+", text, re.MULTILINE):
            violations.append(f"missing required label: {label}")

    name_match = re.search(r"^[ \t]*name\s*:\s*['\"]?([a-zA-Z0-9._-]+)['\"]?", text, re.MULTILINE)
    violations.extend(_check_naming(name_match.group(1) if name_match else ""))

    for required_kind in ("Namespace", "ResourceQuota", "NetworkPolicy"):
        if not re.search(rf"^[ \t]*kind\s*:\s*{required_kind}\b", text, re.MULTILINE):
            violations.append(f"tenant isolation manifest must include kind: {required_kind}")

    if not re.search(r"\bIngress\b", text) or not re.search(r"\bEgress\b", text):
        violations.append("NetworkPolicy must enforce default-deny for both Ingress and Egress")

    return violations


def validate_k8s_app_content(text: str) -> list[str]:
    """Validate Kubernetes application Deployment + Service YAML against platform-standards.md."""
    violations: list[str] = []
    for label in ("owner", "costcenter", "env"):
        if not re.search(rf"^[ \t]*{label}\s*:\s*\S+", text, re.MULTILINE):
            violations.append(f"missing required label: {label}")

    name_match = re.search(r"^[ \t]*name\s*:\s*['\"]?([a-zA-Z0-9._-]+)['\"]?", text, re.MULTILINE)
    violations.extend(_check_naming(name_match.group(1) if name_match else ""))

    if not re.search(r"^[ \t]*runAsNonRoot\s*:\s*true\b", text, re.MULTILINE):
        violations.append("missing securityContext.runAsNonRoot: true")
    if not re.search(r"^[ \t]*allowPrivilegeEscalation\s*:\s*false\b", text, re.MULTILINE):
        violations.append("missing securityContext.allowPrivilegeEscalation: false")

    if not re.search(r"^[ \t]*requests\s*:", text, re.MULTILINE):
        violations.append("missing container resources.requests (cpu and memory)")
    if not re.search(r"^[ \t]*limits\s*:", text, re.MULTILINE):
        violations.append("missing container resources.limits (cpu and memory)")
    if not re.search(r"^[ \t]*cpu\s*:", text, re.MULTILINE):
        violations.append("missing cpu resource specification")
    if not re.search(r"^[ \t]*memory\s*:", text, re.MULTILINE):
        violations.append("missing memory resource specification")

    images = re.findall(r"^[ \t]*(?:-\s*)?image\s*:\s*['\"]?([^\s'\"]+)['\"]?", text, re.MULTILINE)
    if not images:
        violations.append("missing container image declaration")
    else:
        for img in images:
            if ":" not in img.rsplit("/", 1)[-1]:
                violations.append(f"image '{img}' must declare an explicit immutable tag")
            elif img.endswith(":latest"):
                violations.append(f"image '{img}' uses forbidden ':latest' tag")

    if re.search(r"^[ \t]*type\s*:\s*(LoadBalancer|NodePort)\b", text, re.MULTILINE):
        violations.append("service type LoadBalancer/NodePort is forbidden; use ClusterIP")

    return violations


@dataclass
class PlatformMCPService:
    """Stateless-friendly HTTP + JSON-RPC 2.0 MCP server backing on-premise platform demos."""

    seed_path: Path
    runtime_dir: Path
    workspace_root: Path
    auth_token: str
    max_calls_per_minute: int = 20
    window_seconds: int = 60
    time_fn: Callable[[], float] = field(default=time.time)
    _catalog: dict[str, Any] = field(init=False, repr=False)
    _call_timestamps: list[float] = field(default_factory=list, init=False, repr=False)

    def __post_init__(self) -> None:
        self.runtime_dir = Path(self.runtime_dir)
        self.workspace_root = Path(self.workspace_root).resolve()
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self._catalog = json.loads(Path(self.seed_path).read_text(encoding="utf-8"))
        self.calls_log_path = self.runtime_dir / "calls.jsonl"

    def _is_authorized(self, headers: dict[str, str]) -> bool:
        if not self.auth_token:
            return False
        lowered = {k.lower(): v for k, v in headers.items()}
        auth_val = lowered.get("authorization", "").strip()
        if not auth_val.startswith("Bearer "):
            return False
        provided = auth_val[len("Bearer ") :].strip()
        return hmac.compare_digest(provided, self.auth_token)

    def _record_call(self, action: str, result: str, details: dict[str, Any] | None = None) -> None:
        entry: dict[str, Any] = {
            "time": _utc_iso(),
            "action": action,
            "result": result,
        }
        if details:
            entry["details"] = details
        with self.calls_log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, separators=(",", ":"), ensure_ascii=False) + "\n")

    def _check_rate_limit(self) -> bool:
        now = self.time_fn()
        cutoff = now - self.window_seconds
        self._call_timestamps = [ts for ts in self._call_timestamps if ts > cutoff]
        if len(self._call_timestamps) >= self.max_calls_per_minute:
            return True
        self._call_timestamps.append(now)
        return False

    def _tool_definitions(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "list_teams",
                "description": "List all registered platform teams (read-only).",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False,
                },
            },
            {
                "name": "list_resources",
                "description": "List provisioned on-prem resources owned by a team (read-only).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "team": {"type": "string", "description": "Team identifier (e.g. payments)"}
                    },
                    "required": ["team"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "get_tags",
                "description": "Fetch mandatory governance metadata for a resource (read-only).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "resource": {"type": "string", "description": "Resource name"}
                    },
                    "required": ["resource"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "validate_golden_path",
                "description": "Validate an on-prem Ansible playbook, K8s tenant isolation manifest, or K8s app manifest against platform standards (read-only).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "target_path": {
                            "type": "string",
                            "description": "Workspace-relative path to the file (e.g. apps/generated/logistics-dev-api.yaml)",
                        },
                        "kind": {
                            "type": "string",
                            "enum": ["ansible", "k8s-tenant", "k8s-app"],
                            "description": "Artifact type: ansible, k8s-tenant, or k8s-app",
                        },
                    },
                    "required": ["target_path", "kind"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "trigger_pipeline_dry_run",
                "description": "Simulate an on-prem CI/CD deployment pipeline in dry-run mode without mutating cluster or host state.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "pipeline_name": {
                            "type": "string",
                            "description": "Target environment pipeline name",
                        },
                        "dry_run": {
                            "type": "boolean",
                            "description": "Must be true; live runs are blocked by platform policy",
                        },
                    },
                    "required": ["pipeline_name"],
                    "additionalProperties": False,
                },
            },
            {
                "name": "create_ticket",
                "description": "Create an approved platform change ticket in runtime state (mutating action; requires human approval).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "team": {"type": "string", "description": "Registered team name"},
                        "title": {"type": "string", "description": "Short ticket title"},
                        "summary": {"type": "string", "description": "Optional summary"},
                    },
                    "required": ["team", "title"],
                    "additionalProperties": False,
                },
            },
        ]

    def _execute_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if self._check_rate_limit():
            self._record_call(name, "429", {"reason": "rate_limited"})
            return _text_tool_result(
                {"status": 429, "error": "rate limit exceeded; retry once after backoff"},
                is_error=True,
            )

        teams: list[str] = self._catalog.get("teams", [])
        resources_map: dict[str, list[str]] = self._catalog.get("resources", {})
        tags_map: dict[str, dict[str, str]] = self._catalog.get("tags", {})

        if name == "list_teams":
            self._record_call("list_teams", "ok")
            return _text_tool_result({"teams": teams})

        if name == "list_resources":
            team = str(args.get("team", "")).strip()
            if not team or team not in teams:
                self._record_call("list_resources", "404", {"team": team})
                return _text_tool_result(
                    {"status": 404, "error": f"unknown team: {team}"},
                    is_error=True,
                )
            self._record_call("list_resources", "ok", {"team": team})
            return _text_tool_result(
                {"team": team, "resources": resources_map.get(team, [])}
            )

        if name == "get_tags":
            res = str(args.get("resource", "")).strip()
            if not res or res not in tags_map:
                self._record_call("get_tags", "404", {"resource": res})
                return _text_tool_result(
                    {"status": 404, "error": f"unknown resource: {res}"},
                    is_error=True,
                )
            self._record_call("get_tags", "ok", {"resource": res})
            return _text_tool_result({"resource": res, "tags": tags_map[res]})

        if name == "validate_golden_path":
            rel_path = str(args.get("target_path", "")).strip()
            kind = str(args.get("kind", "")).strip().lower()
            if not rel_path or kind not in ALLOWED_KINDS:
                self._record_call("validate_golden_path", "400", {"target_path": rel_path, "kind": kind})
                return _text_tool_result(
                    {
                        "status": 400,
                        "error": "target_path and kind ('ansible'|'k8s-tenant'|'k8s-app') are required",
                    },
                    is_error=True,
                )
            candidate = (self.workspace_root / rel_path).resolve()
            if candidate != self.workspace_root and self.workspace_root not in candidate.parents:
                self._record_call("validate_golden_path", "403", {"reason": "path_traversal"})
                return _text_tool_result(
                    {"status": 403, "error": "path traversal outside workspace is forbidden"},
                    is_error=True,
                )
            if not candidate.is_file():
                self._record_call("validate_golden_path", "404", {"target_path": rel_path})
                return _text_tool_result(
                    {"status": 404, "error": f"file not found: {rel_path}"},
                    is_error=True,
                )
            content = candidate.read_text(encoding="utf-8")
            validators = {
                "ansible": validate_ansible_content,
                "k8s-tenant": validate_k8s_tenant_content,
                "k8s-app": validate_k8s_app_content,
            }
            violations = validators[kind](content)
            if violations:
                self._record_call(
                    "validate_golden_path",
                    "fail",
                    {"target_path": rel_path, "kind": kind, "violations": len(violations)},
                )
                return _text_tool_result(
                    {
                        "status": "FAIL",
                        "target_path": rel_path,
                        "kind": kind,
                        "violations": violations,
                    },
                    is_error=True,
                )
            self._record_call("validate_golden_path", "pass", {"target_path": rel_path, "kind": kind})
            return _text_tool_result(
                {"status": "PASS", "target_path": rel_path, "kind": kind, "violations": []}
            )

        if name == "trigger_pipeline_dry_run":
            pipeline_name = str(args.get("pipeline_name", "")).strip()
            dry_run = args.get("dry_run", True)
            if not pipeline_name:
                self._record_call("trigger_pipeline_dry_run", "400")
                return _text_tool_result(
                    {"status": 400, "error": "pipeline_name is required"},
                    is_error=True,
                )
            if dry_run is not True:
                self._record_call("trigger_pipeline_dry_run", "403", {"pipeline": pipeline_name})
                return _text_tool_result(
                    {"status": 403, "error": "live pipeline runs are blocked; set dry_run=true"},
                    is_error=True,
                )
            self._record_call("trigger_pipeline_dry_run", "ok", {"pipeline": pipeline_name})
            return _text_tool_result(
                {
                    "status": "dry-run-ok",
                    "pipeline": pipeline_name,
                    "stages": ["policy-check", "syntax-and-diff", "verify-dry-run"],
                    "changed": False,
                }
            )

        if name == "create_ticket":
            team = str(args.get("team", "")).strip()
            title = str(args.get("title", "")).strip()
            summary = str(args.get("summary", "")).strip()
            if not team or not title:
                self._record_call("create_ticket", "400")
                return _text_tool_result(
                    {"status": 400, "error": "team and title are required"},
                    is_error=True,
                )
            if team not in teams:
                self._record_call("create_ticket", "404", {"team": team})
                return _text_tool_result(
                    {"status": 404, "error": f"unknown team: {team}"},
                    is_error=True,
                )
            existing = sorted(self.runtime_dir.glob("ticket-*.json"))
            ticket_num = len(existing) + 1
            ticket_id = f"TCK-{ticket_num}"
            ticket = {
                "id": ticket_id,
                "team": team,
                "title": title,
                "summary": summary,
                "created": _utc_iso(),
            }
            (self.runtime_dir / f"ticket-{ticket_num}.json").write_text(
                json.dumps(ticket, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            self._record_call("create_ticket", "ok", {"id": ticket_id, "team": team})
            return _text_tool_result(ticket)

        self._record_call(name, "404", {"reason": "unknown_tool"})
        return _text_tool_result({"status": 404, "error": f"unknown tool: {name}"}, is_error=True)

    def _handle_jsonrpc(self, req: dict[str, Any]) -> tuple[int, dict[str, str], bytes]:
        if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or "method" not in req:
            return _json_response(
                400,
                {
                    "jsonrpc": "2.0",
                    "id": req.get("id") if isinstance(req, dict) else None,
                    "error": {"code": -32600, "message": "Invalid Request"},
                },
            )

        method = req["method"]
        params = req.get("params") or {}

        if "id" not in req:
            return 202, {"Content-Type": "application/json"}, b""

        req_id = req["id"]

        if method == "initialize":
            client_proto = str(params.get("protocolVersion", DEFAULT_PROTOCOL))
            proto = client_proto if client_proto in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
            session_id = str(uuid.uuid4())
            return _json_response(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": proto,
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": "platform-mcp", "version": "1.0.0"},
                    },
                },
                extra_headers={"Mcp-Session-Id": session_id},
            )

        if method == "ping":
            return _json_response(200, {"jsonrpc": "2.0", "id": req_id, "result": {}})

        if method == "tools/list":
            return _json_response(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"tools": self._tool_definitions()},
                },
            )

        if method == "tools/call":
            tool_name = str(params.get("name", "")).strip()
            arguments = params.get("arguments") or {}
            if not isinstance(arguments, dict):
                return _json_response(
                    200,
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32602, "message": "arguments must be an object"},
                    },
                )
            result = self._execute_tool(tool_name, arguments)
            return _json_response(200, {"jsonrpc": "2.0", "id": req_id, "result": result})

        return _json_response(
            200,
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            },
        )

    def handle_http_request(
        self,
        method: str,
        path: str,
        headers: dict[str, str],
        body: bytes = b"",
    ) -> tuple[int, dict[str, str], bytes]:
        clean_path = path.split("?", 1)[0]
        upper_method = method.upper()

        if upper_method == "GET" and clean_path == "/health":
            return _json_response(200, {"status": "ok", "service": "platform-mcp"})

        if clean_path in {"/audit", "/mcp"} and not self._is_authorized(headers):
            return _json_response(401, {"error": "unauthorized: valid Bearer token required"})

        if upper_method == "GET" and clean_path == "/audit":
            entries: list[dict[str, Any]] = []
            if self.calls_log_path.is_file():
                for line in self.calls_log_path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        entries.append(json.loads(line))
            return _json_response(200, {"count": len(entries), "entries": entries})

        if clean_path == "/mcp":
            if upper_method == "DELETE":
                return _json_response(200, {"status": "session-closed"})
            if upper_method != "POST":
                return _json_response(405, {"error": "method not allowed; use POST /mcp"})
            try:
                decoded = json.loads(body.decode("utf-8") if body else "{}")
            except (UnicodeDecodeError, json.JSONDecodeError):
                return _json_response(
                    400,
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "Parse error"},
                    },
                )
            return self._handle_jsonrpc(decoded)

        return _json_response(404, {"error": f"not found: {clean_path}"})
