# Vibistic skills

The skills Vibistic uses day to day, shared as examples. They are written for Claude Code and for the vibistic-hq repos, so they name those repos, files and apps. For a version that works with any coding agent and any repo, start with [multi-agent-github-workflow](../multi-agent-github-workflow/SKILL.md).

| Skill | What it does |
|---|---|
| [github-issue-workflow](github-issue-workflow/SKILL.md) | Takes an issue to a merged, deployed change: branch, code and tests, a draft PR, Codex review rounds until nothing is left, merge, deploy, live check. Claude codes, Codex reviews. |
| [vibistic-seo-cards-sync](vibistic-seo-cards-sync/SKILL.md) | Keeps each app's search content (feature cards, Q&A, title, description, JSON-LD, llms.txt) true to what the code does, in the same PR as the feature. |
| [vibistic-docs-sync](vibistic-docs-sync/SKILL.md) | After a change goes live, updates the plain-language "How It Works" doc for each app and component it touched. |
| [vibistic-whats-new](vibistic-whats-new/SKILL.md) | Writes the daily release notes at vibistic.com/whats-new from what merged and went live. `gather.py` lists the day's merged PRs. |

Read more: [Claude codes, Codex reviews](https://vibistic.com/blog/claude-codes-codex-reviews).
