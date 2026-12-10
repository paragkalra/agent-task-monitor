# agent-task-monitor

Local dashboard and event-ingestion service for tracking coding tasks,
PRs, skill usage, and review coverage across multiple AI agents.

Use this repo when you want:

- one coding agent and one or more review agents
- a local dashboard showing task, ticket, PR, and skill activity
- expected-vs-observed skill checking
- notifications when a task finishes without required skills being run

## Start here

If you are an agent or wrapper author, read these in order:

1. [Quick Start](docs/QUICKSTART.md)
2. [Agent Integration Guide](docs/AGENT-INTEGRATION.md)
3. [HTTP API Examples](docs/API-EXAMPLES.md)

If you only want to run the server locally:

```bash
python3 -m agent_task_monitor.server
```

Then open:

```text
http://127.0.0.1:8765
```

## What it does

- tracks tasks, tickets, branches, PRs, and status
- records which agent implemented a task and which agents reviewed it
- records explicit review rounds and findings counts
- stores expected skills for each task
- records actual skill runs reported by agents or wrappers
- flags missing expected skills when a task is evaluated or completed
- optionally sends webhook or SMTP email alerts for missing skills

## Repo layout

```text
agent-task-monitor/
├── agent_task_monitor/
│   ├── client.py
│   ├── notifications.py
│   ├── server.py
│   ├── storage.py
│   └── tests/
└── agents/
    └── skills/
        ├── multi-agent-github-workflow/
        └── vibistic/            # Vibistic's own skills, as examples
```

## Run the dashboard

From the repo root:

```bash
python3 -m agent_task_monitor.server
```

Then open:

```text
http://127.0.0.1:8765
```

By default the SQLite database is created at:

```text
~/.local/share/agent-task-monitor/dashboard.sqlite3
```

You can override that location:

```bash
python3 -m agent_task_monitor.server --db /tmp/agent-task-monitor.sqlite3
```

## Report events from agents

Start a task:

```bash
python3 -m agent_task_monitor.client start \
  --title "Add dashboard monitor" \
  --repo "owner/repo" \
  --ticket-ref "#123" \
  --primary-agent claude \
  --review-agent codex \
  --review-agent gemini \
  --expected-skill multi-agent-github-workflow \
  --expected-skill security-review
```

Record a skill run:

```bash
python3 -m agent_task_monitor.client skill \
  --task-id <task-id> \
  --skill-name multi-agent-github-workflow \
  --agent-name claude \
  --phase implementation
```

Record a PR:

```bash
python3 -m agent_task_monitor.client pr \
  --task-id <task-id> \
  --number 42 \
  --url "https://github.com/owner/repo/pull/42" \
  --title "Add dashboard monitor (#123)"
```

Record a review round:

```bash
python3 -m agent_task_monitor.client review \
  --task-id <task-id> \
  --reviewer-agent codex \
  --round-number 1 \
  --findings-count 3 \
  --summary "Initial adversarial review"
```

Record a review round with structured findings:

```bash
cat > findings-round-1.json <<'json'
[
  {
    "severity": "high",
    "title": "Authorization bypass in update endpoint",
    "file": "api/tasks.py",
    "line": 84,
    "status": "open",
    "summary": "Route updates another user's task without ownership check."
  },
  {
    "severity": "medium",
    "title": "Missing regression test for invalid input",
    "file": "tests/test_tasks.py",
    "line": 12,
    "status": "open"
  }
]
json

python3 -m agent_task_monitor.client review \
  --task-id <task-id> \
  --reviewer-agent codex \
  --round-number 1 \
  --summary "Initial adversarial review" \
  --findings-file findings-round-1.json
```

Finish and evaluate a task:

```bash
python3 -m agent_task_monitor.client finish --task-id <task-id>
```

Explicit evaluation without finishing:

```bash
python3 -m agent_task_monitor.client evaluate --task-id <task-id> --notify
```

## Recommended event flow

For a normal coding task, report events in this order:

1. `start`
2. one or more `skill`
3. optional `pr`
4. one or more `review`
5. optional more `skill` events from review agents
6. `finish`

Example:

```bash
python3 -m agent_task_monitor.client start \
  --task-id task-123 \
  --title "Implement issue #123" \
  --repo "owner/repo" \
  --ticket-ref "#123" \
  --branch "feat/issue-123" \
  --primary-agent claude \
  --review-agent codex \
  --review-agent gemini \
  --expected-skill multi-agent-github-workflow \
  --expected-skill security-review

python3 -m agent_task_monitor.client skill \
  --task-id task-123 \
  --skill-name multi-agent-github-workflow \
  --agent-name claude \
  --phase implementation

python3 -m agent_task_monitor.client pr \
  --task-id task-123 \
  --number 42 \
  --url "https://github.com/owner/repo/pull/42" \
  --title "Implement issue #123 (#42)"

python3 -m agent_task_monitor.client review \
  --task-id task-123 \
  --reviewer-agent codex \
  --round-number 1 \
  --findings-count 3 \
  --summary "Initial review"

python3 -m agent_task_monitor.client finish --task-id task-123
```

## HTTP API

- `POST /api/tasks/start`
- `POST /api/tasks/<task_id>/skills`
- `POST /api/tasks/<task_id>/prs`
- `POST /api/tasks/<task_id>/reviews`
- `POST /api/tasks/<task_id>/finish`
- `POST /api/tasks/<task_id>/evaluate`
- `GET /api/tasks`
- `GET /api/tasks/<task_id>`
- `GET /`

All POST routes accept JSON.

For copy-paste request examples, see [docs/API-EXAMPLES.md](docs/API-EXAMPLES.md).

## Notifications

Webhook alert:

```bash
export AGENT_TASK_MONITOR_ALERT_WEBHOOK_URL="https://example.com/webhook"
```

SMTP email alert:

```bash
export AGENT_TASK_MONITOR_SMTP_HOST="smtp.example.com"
export AGENT_TASK_MONITOR_SMTP_PORT="587"
export AGENT_TASK_MONITOR_SMTP_FROM="alerts@example.com"
export AGENT_TASK_MONITOR_SMTP_TO="you@example.com"
export AGENT_TASK_MONITOR_SMTP_USERNAME="user"
export AGENT_TASK_MONITOR_SMTP_PASSWORD="pass"
```

## Generic workflow skill

The generalized GitHub issue to PR workflow skill lives at:

[`agents/skills/multi-agent-github-workflow/SKILL.md`](agents/skills/multi-agent-github-workflow/SKILL.md)

This is intended to be copied or synced into any agent's skill path.

## Typical ways agents use this repo

`agent-task-monitor` is usually not the main agent process. Instead:

- a shell wrapper starts the dashboard server once
- a coding-agent launcher reports `start`
- the coding agent or its wrapper reports implementation skill usage
- review agents report review skill usage
- the orchestrator reports PR creation and final `finish`

If your agents can run shell commands, use the CLI in
[`agent_task_monitor/client.py`](agent_task_monitor/client.py).

If your agents prefer direct HTTP calls, use the local API on
`http://127.0.0.1:8765`.

## Tests

```bash
python3 -m unittest discover -s agent_task_monitor/tests
```

## License

MIT. See [LICENSE](LICENSE).
