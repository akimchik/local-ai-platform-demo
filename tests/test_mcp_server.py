"""In-process HTTP and JSON-RPC 2.0 tests for PlatformMCPService (zero sockets)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "mcp-server"))

from mcp_core import PlatformMCPService  # noqa: E402
from server import make_handler  # noqa: E402


class TestPlatformMCPServer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.workspace_root = self.tmp_path / "workspace"
        self.workspace_root.mkdir()
        (self.workspace_root / "infra" / "generated").mkdir(parents=True)
        (self.workspace_root / "apps" / "generated").mkdir(parents=True)

        src_ws = REPO_ROOT / "workspace"
        self.good_ansible = (
            src_ws / "infra" / "examples" / "host-baseline-compliant.ansible.yml"
        ).read_text(encoding="utf-8")
        self.bad_ansible = (
            src_ws / "infra" / "examples" / "host-baseline-noncompliant.ansible.yml"
        ).read_text(encoding="utf-8")
        self.good_tenant = (
            src_ws / "infra" / "examples" / "tenant-isolation-compliant.yaml"
        ).read_text(encoding="utf-8")
        self.bad_tenant = (
            src_ws / "infra" / "examples" / "tenant-isolation-noncompliant.yaml"
        ).read_text(encoding="utf-8")
        self.good_k8s_app = (
            src_ws / "apps" / "examples" / "service-compliant.yaml"
        ).read_text(encoding="utf-8")
        self.bad_k8s_app = (
            src_ws / "apps" / "examples" / "service-noncompliant.yaml"
        ).read_text(encoding="utf-8")

        (self.workspace_root / "infra" / "generated" / "good.ansible.yml").write_text(
            self.good_ansible, encoding="utf-8"
        )
        (self.workspace_root / "infra" / "generated" / "bad.ansible.yml").write_text(
            self.bad_ansible, encoding="utf-8"
        )
        (self.workspace_root / "infra" / "generated" / "good.tenant.yaml").write_text(
            self.good_tenant, encoding="utf-8"
        )
        (self.workspace_root / "infra" / "generated" / "bad.tenant.yaml").write_text(
            self.bad_tenant, encoding="utf-8"
        )
        (self.workspace_root / "apps" / "generated" / "good.yaml").write_text(
            self.good_k8s_app, encoding="utf-8"
        )
        (self.workspace_root / "apps" / "generated" / "bad.yaml").write_text(
            self.bad_k8s_app, encoding="utf-8"
        )

        self.token = "secret-unit-test-token-123"
        self.now = 1_700_000_000.0
        self.service = PlatformMCPService(
            seed_path=REPO_ROOT / "mcp-server" / "state" / "seed" / "catalog.json",
            runtime_dir=self.tmp_path / "runtime",
            workspace_root=self.workspace_root,
            auth_token=self.token,
            max_calls_per_minute=20,
            time_fn=lambda: self.now,
        )
        self.auth_headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _post_mcp(self, payload: dict, headers: dict[str, str] | None = None) -> tuple[int, dict, dict]:
        req_headers = self.auth_headers if headers is None else headers
        status, resp_headers, body = self.service.handle_http_request(
            "POST",
            "/mcp",
            req_headers,
            json.dumps(payload).encode("utf-8"),
        )
        parsed = json.loads(body.decode("utf-8")) if body else {}
        return status, resp_headers, parsed

    def _call_tool(self, name: str, arguments: dict, req_id: int = 1) -> dict:
        status, _, data = self._post_mcp(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
        )
        self.assertEqual(status, 200)
        return data["result"]

    def test_health_and_auth_enforcement(self) -> None:
        status, _, body = self.service.handle_http_request("GET", "/health", {})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

        status_unauth, _, _ = self._post_mcp({"jsonrpc": "2.0", "id": 1, "method": "ping"}, headers={})
        self.assertEqual(status_unauth, 401)

        status_bad_tok, _, _ = self.service.handle_http_request(
            "GET", "/audit", {"Authorization": "Bearer wrong-token"}
        )
        self.assertEqual(status_bad_tok, 401)

    def test_http_method_and_parse_error_handling(self) -> None:
        status_get, _, _ = self.service.handle_http_request("GET", "/mcp", self.auth_headers)
        self.assertEqual(status_get, 405)

        status_bad_json, _, body = self.service.handle_http_request("POST", "/mcp", self.auth_headers, b"{not-json")
        self.assertEqual(status_bad_json, 400)
        self.assertEqual(json.loads(body)["error"]["code"], -32700)

    def test_initialize_notification_ping_and_tools_list(self) -> None:
        status, headers, data = self._post_mcp(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26"},
            }
        )
        self.assertEqual(status, 200)
        self.assertIn("Mcp-Session-Id", headers)
        self.assertEqual(data["result"]["protocolVersion"], "2025-03-26")

        notif_status, _, notif_data = self._post_mcp(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}
        )
        self.assertEqual(notif_status, 202)
        self.assertEqual(notif_data, {})

        _, _, ping_data = self._post_mcp({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        self.assertEqual(ping_data["result"], {})

        _, _, tools_data = self._post_mcp({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        tool_names = {t["name"] for t in tools_data["result"]["tools"]}
        self.assertEqual(
            tool_names,
            {
                "list_teams",
                "list_resources",
                "get_tags",
                "validate_golden_path",
                "trigger_pipeline_dry_run",
                "create_ticket",
            },
        )

    def test_catalog_reads_and_404s(self) -> None:
        teams_res = self._call_tool("list_teams", {})
        self.assertFalse(teams_res["isError"])
        self.assertIn("payments", json.loads(teams_res["content"][0]["text"])["teams"])

        res_ok = self._call_tool("list_resources", {"team": "logistics"})
        self.assertFalse(res_ok["isError"])
        self.assertIn("logistics-dev-tracking-api", json.loads(res_ok["content"][0]["text"])["resources"])

        res_404 = self._call_tool("list_resources", {"team": "ghost"})
        self.assertTrue(res_404["isError"])
        self.assertEqual(json.loads(res_404["content"][0]["text"])["status"], 404)

        tags_ok = self._call_tool("get_tags", {"resource": "payments-test-ns"})
        self.assertFalse(tags_ok["isError"])
        self.assertEqual(json.loads(tags_ok["content"][0]["text"])["tags"]["costcenter"], "cc-2210")

        node_tags = self._call_tool("get_tags", {"resource": "payments-test-node"})
        self.assertFalse(node_tags["isError"])
        self.assertEqual(json.loads(node_tags["content"][0]["text"])["tags"]["env"], "test")

        tags_404 = self._call_tool("get_tags", {"resource": "missing-res"})
        self.assertTrue(tags_404["isError"])
        self.assertEqual(json.loads(tags_404["content"][0]["text"])["status"], 404)

    def test_validate_golden_path_and_path_traversal_guard(self) -> None:
        ansible_ok = self._call_tool(
            "validate_golden_path",
            {"target_path": "infra/generated/good.ansible.yml", "kind": "ansible"},
        )
        self.assertFalse(ansible_ok["isError"])
        self.assertEqual(json.loads(ansible_ok["content"][0]["text"])["status"], "PASS")

        ansible_bad = self._call_tool(
            "validate_golden_path",
            {"target_path": "infra/generated/bad.ansible.yml", "kind": "ansible"},
        )
        self.assertTrue(ansible_bad["isError"])
        self.assertGreaterEqual(len(json.loads(ansible_bad["content"][0]["text"])["violations"]), 5)

        tenant_ok = self._call_tool(
            "validate_golden_path",
            {"target_path": "infra/generated/good.tenant.yaml", "kind": "k8s-tenant"},
        )
        self.assertFalse(tenant_ok["isError"])

        tenant_bad = self._call_tool(
            "validate_golden_path",
            {"target_path": "infra/generated/bad.tenant.yaml", "kind": "k8s-tenant"},
        )
        self.assertTrue(tenant_bad["isError"])

        k8s_ok = self._call_tool(
            "validate_golden_path",
            {"target_path": "apps/generated/good.yaml", "kind": "k8s-app"},
        )
        self.assertFalse(k8s_ok["isError"])

        k8s_bad = self._call_tool(
            "validate_golden_path",
            {"target_path": "apps/generated/bad.yaml", "kind": "k8s-app"},
        )
        self.assertTrue(k8s_bad["isError"])

        missing = self._call_tool(
            "validate_golden_path",
            {"target_path": "infra/generated/missing.yaml", "kind": "k8s-tenant"},
        )
        self.assertTrue(missing["isError"])
        self.assertEqual(json.loads(missing["content"][0]["text"])["status"], 404)

        traversal = self._call_tool(
            "validate_golden_path",
            {"target_path": "../../etc/passwd", "kind": "ansible"},
        )
        self.assertTrue(traversal["isError"])
        self.assertEqual(json.loads(traversal["content"][0]["text"])["status"], 403)

    def test_pipeline_dry_run_ticket_audit_and_rate_limit(self) -> None:
        dry_ok = self._call_tool("trigger_pipeline_dry_run", {"pipeline_name": "logistics-dev", "dry_run": True})
        self.assertFalse(dry_ok["isError"])

        live_blocked = self._call_tool("trigger_pipeline_dry_run", {"pipeline_name": "logistics-dev", "dry_run": False})
        self.assertTrue(live_blocked["isError"])
        self.assertEqual(json.loads(live_blocked["content"][0]["text"])["status"], 403)

        tck = self._call_tool("create_ticket", {"team": "payments", "title": "Provision on-prem test tenant"})
        self.assertFalse(tck["isError"])
        tck_payload = json.loads(tck["content"][0]["text"])
        self.assertEqual(tck_payload["id"], "TCK-1")
        self.assertTrue((self.tmp_path / "runtime" / "ticket-1.json").is_file())

        audit_status, _, audit_body = self.service.handle_http_request("GET", "/audit", self.auth_headers)
        self.assertEqual(audit_status, 200)
        audit_data = json.loads(audit_body)
        self.assertGreaterEqual(audit_data["count"], 3)
        self.assertNotIn(self.token, audit_body.decode("utf-8"))

        tight_service = PlatformMCPService(
            seed_path=REPO_ROOT / "mcp-server" / "state" / "seed" / "catalog.json",
            runtime_dir=self.tmp_path / "runtime-tight",
            workspace_root=self.workspace_root,
            auth_token=self.token,
            max_calls_per_minute=2,
            time_fn=lambda: self.now,
        )
        for idx in range(2):
            st, _, raw = tight_service.handle_http_request(
                "POST",
                "/mcp",
                self.auth_headers,
                json.dumps({"jsonrpc": "2.0", "id": idx, "method": "tools/call", "params": {"name": "list_teams", "arguments": {}}}).encode(),
            )
            self.assertEqual(st, 200)
            self.assertFalse(json.loads(raw)["result"]["isError"])

        st, _, raw = tight_service.handle_http_request(
            "POST",
            "/mcp",
            self.auth_headers,
            json.dumps({"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "list_teams", "arguments": {}}}).encode(),
        )
        self.assertEqual(st, 200)
        res_429 = json.loads(raw)["result"]
        self.assertTrue(res_429["isError"])
        self.assertEqual(json.loads(res_429["content"][0]["text"])["status"], 429)

    def test_http_handler_swallows_client_disconnect_errors(self) -> None:
        handler_cls = make_handler(self.service)
        handler = handler_cls.__new__(handler_cls)

        class _BrokenWriter:
            def write(self, _data: bytes) -> int:
                raise ConnectionResetError("client closed connection")

        handler.headers = {"Content-Length": "0"}
        handler.path = "/health"
        handler.wfile = _BrokenWriter()  # type: ignore[assignment]
        handler.send_response = lambda _code: None  # type: ignore[method-assign]
        handler.send_header = lambda _k, _v: None  # type: ignore[method-assign]
        handler.end_headers = lambda: None  # type: ignore[method-assign]

        handler._dispatch("GET")


if __name__ == "__main__":
    unittest.main()
