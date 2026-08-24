from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from agent_task_monitor.server import MonitorHandler
from agent_task_monitor.storage import AgentTaskStore


class HttpServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        MonitorHandler.store = AgentTaskStore(Path(self.temp_dir.name) / "monitor.sqlite3")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), MonitorHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"
        self.addCleanup(self._cleanup_server)

    def _cleanup_server(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def _post(self, path: str, payload: dict[str, object]) -> tuple[int, dict[str, object]]:
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_dashboard_escapes_html(self) -> None:
        self._post(
            "/api/tasks/start",
            {"task_id": "xss-1", "title": "<script>alert(1)</script>", "repo": 'x" onmouseover="1'},
        )
        with urllib.request.urlopen(f"{self.base_url}/", timeout=5) as response:
            body = response.read().decode("utf-8")
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", body)
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertIn("x&quot; onmouseover=&quot;1", body)

    def test_missing_required_field_returns_400(self) -> None:
        status, payload = self._post("/api/tasks/start", {"repo": "owner/repo"})
        self.assertEqual(status, 400)
        self.assertIn("missing required field: title", payload["error"])

    def test_missing_task_returns_404(self) -> None:
        status, payload = self._post(
            "/api/tasks/no-such-task/skills",
            {"skill_name": "multi-agent-github-workflow", "agent_name": "claude"},
        )
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"], "not found")

    def test_request_body_limit_returns_413(self) -> None:
        huge_payload = {"task_id": "big", "title": "x" * (1024 * 1024 + 1)}
        request = urllib.request.Request(
            f"{self.base_url}/api/tasks/start",
            data=json.dumps(huge_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(ctx.exception.code, 413)

    def test_finish_succeeds_when_notifications_fail(self) -> None:
        self._post(
            "/api/tasks/start",
            {"task_id": "notify-1", "title": "Notify task", "expected_skills": ["security-review"]},
        )
        import agent_task_monitor.server as server_module

        original = server_module.send_notifications
        server_module.send_notifications = lambda subject, body: (_ for _ in ()).throw(
            RuntimeError("smtp down")
        )
        try:
            status, payload = self._post("/api/tasks/notify-1/finish", {"status": "completed"})
        finally:
            server_module.send_notifications = original
        self.assertEqual(status, 200)
        self.assertEqual(payload["task"]["status"], "completed")
        self.assertIn("notification delivery failed", payload["warnings"][0])
