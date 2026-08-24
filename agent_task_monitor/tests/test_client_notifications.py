from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from agent_task_monitor import client, notifications


class ClientTests(unittest.TestCase):
    def test_post_json_surfaces_server_error_message(self) -> None:
        error = urllib.error.HTTPError(
            url="http://example.test",
            code=400,
            msg="Bad Request",
            hdrs=None,
            fp=io.BytesIO(b'{"error":"missing required field: title"}'),
        )
        with mock.patch("urllib.request.urlopen", side_effect=error):
            with self.assertRaises(SystemExit) as ctx:
                client.post_json("http://example.test", {"title": ""})
        self.assertIn("missing required field: title", str(ctx.exception))

    def test_review_command_reports_missing_findings_file_cleanly(self) -> None:
        with mock.patch(
            "sys.argv",
            [
                "agent_task_monitor.client",
                "review",
                "--task-id",
                "task-1",
                "--reviewer-agent",
                "codex",
                "--findings-file",
                "/tmp/does-not-exist.json",
            ],
        ):
            with self.assertRaises(SystemExit) as ctx:
                client.main()
        self.assertIn("--findings-file not found", str(ctx.exception))

    def test_review_command_reports_invalid_findings_json_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "findings.json"
            path.write_text("{not-json")
            with mock.patch(
                "sys.argv",
                [
                    "agent_task_monitor.client",
                    "review",
                    "--task-id",
                    "task-1",
                    "--reviewer-agent",
                    "codex",
                    "--findings-file",
                    str(path),
                ],
            ):
                with self.assertRaises(SystemExit) as ctx:
                    client.main()
        self.assertIn("--findings-file is not valid JSON", str(ctx.exception))


class NotificationsTests(unittest.TestCase):
    def test_send_notifications_with_no_channels_returns_empty_list(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(notifications.send_notifications("subject", "body"), [])

    def test_send_notifications_returns_webhook_channel(self) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        with mock.patch.dict(
            os.environ, {"AGENT_TASK_MONITOR_ALERT_WEBHOOK_URL": "https://example.test/hook"}, clear=True
        ):
            with mock.patch("urllib.request.urlopen", return_value=response) as urlopen:
                channels = notifications.send_notifications("subject", "body")
        self.assertEqual(channels, ["webhook"])
        request = urlopen.call_args.args[0]
        self.assertEqual(json.loads(request.data.decode("utf-8"))["text"], "subject\nbody")
