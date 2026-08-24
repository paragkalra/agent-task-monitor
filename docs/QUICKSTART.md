# Quick Start

This guide is for someone who has just been pointed at this repo and
needs to use it immediately.

## 1. Start the server

From the repo root:

```bash
cd /home/pk/repositories/agent-task-monitor
python3 -m agent_task_monitor.server
```

Open the dashboard:

```text
http://127.0.0.1:8765
```

## 2. Create a task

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
```

## 3. Record implementation and review usage

Implementation skill:

```bash
python3 -m agent_task_monitor.client skill \
  --task-id task-123 \
  --skill-name multi-agent-github-workflow \
  --agent-name claude \
  --phase implementation
```

Review round:

```bash
python3 -m agent_task_monitor.client review \
  --task-id task-123 \
  --reviewer-agent codex \
  --round-number 1 \
  --findings-count 2 \
  --summary "Initial review"
```

## 4. Record the PR

```bash
python3 -m agent_task_monitor.client pr \
  --task-id task-123 \
  --number 42 \
  --url "https://github.com/owner/repo/pull/42" \
  --title "Implement issue #123 (#42)"
```

## 5. Finish the task

```bash
python3 -m agent_task_monitor.client finish --task-id task-123
```

When a task finishes, the server compares:

- expected skills
- observed skills

If anything is missing, the dashboard flags it and notifications can be
sent.

## What to point agents at

For workflow expectations:

- [../agents/skills/multi-agent-github-workflow/SKILL.md](../agents/skills/multi-agent-github-workflow/SKILL.md)

For reporting task events:

- [AGENT-INTEGRATION.md](AGENT-INTEGRATION.md)
- [API-EXAMPLES.md](API-EXAMPLES.md)
