from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_task_monitor.storage import AgentTaskStore


class AgentTaskStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.store = AgentTaskStore(Path(self.temp_dir.name) / "monitor.sqlite3")

    def test_missing_expected_skill_is_detected(self) -> None:
        self.store.start_task(
            {
                "task_id": "task-1",
                "title": "Implement feature",
                "repo": "owner/repo",
                "expected_skills": [
                    "multi-agent-github-workflow",
                    "security-review",
                ],
            }
        )
        self.store.record_skill_run(
            "task-1",
            {
                "skill_name": "multi-agent-github-workflow",
                "agent_name": "claude",
            },
        )
        evaluation = self.store.evaluate_task("task-1", notify=False)
        self.assertEqual(evaluation.missing_skills, ["security-review"])

    def test_skill_name_comparison_is_case_insensitive(self) -> None:
        self.store.start_task(
            {
                "task_id": "task-2",
                "title": "Review something",
                "expected_skills": ["Security-Review"],
            }
        )
        self.store.record_skill_run(
            "task-2",
            {
                "skill_name": "security-review",
                "agent_name": "codex",
            },
        )
        evaluation = self.store.evaluate_task("task-2", notify=False)
        self.assertEqual(evaluation.missing_skills, [])

    def test_notifications_are_visible_in_task_view(self) -> None:
        self.store.start_task(
            {
                "task_id": "task-3",
                "title": "Monitor task",
                "expected_skills": ["security-review"],
            }
        )
        self.store.evaluate_task("task-3", notify=True)
        task = self.store.get_task("task-3")
        self.assertEqual(len(task["notifications"]), 1)
        self.assertEqual(task["notifications"][0]["kind"], "missing_skills")

    def test_review_rounds_are_summarized(self) -> None:
        self.store.start_task(
            {
                "task_id": "task-4",
                "title": "Review rounds",
                "review_agents": ["codex"],
            }
        )
        self.store.record_review_round(
            "task-4",
            {
                "reviewer_agent": "codex",
                "findings_count": 3,
                "round_number": 1,
                "summary": "Initial review",
            },
        )
        self.store.record_review_round(
            "task-4",
            {
                "reviewer_agent": "codex",
                "findings_count": 1,
                "round_number": 2,
                "summary": "Follow-up review",
            },
        )
        task = self.store.get_task("task-4")
        self.assertEqual(task["review_summary"]["round_count"], 2)
        self.assertEqual(task["review_summary"]["total_findings"], 4)
        self.assertEqual(task["review_summary"]["findings_display"], "R1:3, R2:1")

    def test_structured_findings_are_stored_and_counted(self) -> None:
        self.store.start_task(
            {
                "task_id": "task-5",
                "title": "Structured findings",
                "review_agents": ["codex"],
            }
        )
        self.store.record_review_round(
            "task-5",
            {
                "reviewer_agent": "codex",
                "round_number": 1,
                "summary": "Initial review",
                "findings": [
                    {
                        "severity": "high",
                        "title": "Authorization bypass",
                        "file": "api/tasks.py",
                        "line": 84,
                        "status": "open",
                    },
                    {
                        "severity": "medium",
                        "title": "Missing regression test",
                        "file": "tests/test_tasks.py",
                        "line": 12,
                        "status": "open",
                    },
                ],
            },
        )
        task = self.store.get_task("task-5")
        self.assertEqual(task["review_rounds"][0]["findings_count"], 2)
        self.assertEqual(len(task["review_rounds"][0]["findings"]), 2)
        self.assertEqual(task["review_summary"]["severity_counts"], {"high": 1, "medium": 1})


if __name__ == "__main__":
    unittest.main()
