---
name: vibistic-docs-sync
description: 'Keep the "Vibistic <Name>: How It Works" Claude Docs (Claude Artifacts) in step with the code. Use after any significant or important change to a vibistic-hq app or component ships (merged and deployed): a feature added, removed or changed in a user-visible way; a rename; a new limit, cost, data source, provider, model or security rule; an architecture, infrastructure, CI or deploy change. Also use when asked to "update the docs/artifacts" for recent work. Finds the matching doc(s), updates only what the change made stale, and reports the link.'
---

# Vibistic docs sync

Every app and component has a plain-language "How It Works" doc in Claude Docs. They drift unless each important change updates them the day it ships. This skill is that step. Creating a brand-new doc is the job of `vibistic-how-it-works-doc`; this skill updates existing ones.

## When it applies

Run it after the change is **merged, deployed and verified live** (the last step of `github-issue-workflow`), once per shipped change, before reporting the work as done.

**Significant (update the doc):**
- A feature added, removed, renamed or changed in a way a visitor would notice.
- A new or changed data source, provider, model, key handling, limit, quota, cost or price.
- Security, privacy or storage changes (what is stored where, what is sent where, CSP hosts).
- Architecture or infrastructure: Workers, D1 tables, Durable Objects, rate-limit namespaces, cron jobs, domains, deploy steps, CI gates.
- A lesson worth keeping from an incident (a bug that reached production, a review finding that changed a rule).
- Anything that makes a sentence, number, table row or diagram label in the doc false.

**Not significant (skip, and say so in one line):** pure refactors, test-only changes, dependency bumps with no behavior change, copy or styling tweaks the doc does not describe, internal renames the doc never mentions.

When unsure, read the doc's relevant section: if nothing in it is now false or missing something a reader would want, skip.

## Which doc

Keep the doc links in one list you own, for example a `docs-links.md` file next to this skill or in your notes (the source of truth; create it on first use and add new docs there). Map the change to its app doc and to every component doc it touches:

| Repo (vibistic-hq) | App doc |
|---|---|
| vibistic-stocks | Stocks |
| vibistic-iex-data | IEX Data |
| vibistic-shared | Shared |
| vibistic-website | Website |
| visa-application | Visa |
| passport-renewal | Passport |
| vibistic-circuits | Circuits |
| vibistic-classroom | Classroom |
| subject-guide | Learn |
| vibistic-tldr | TL;DR |
| vibistic-shortlist | JobHunter |

| The change touches | Component doc |
|---|---|
| Workers, D1, KV, Durable Objects, rate limits, DNS, Pages, crawler settings | Cloudflare |
| CI workflows, branch rules, Dependabot, Actions minutes | GitHub |
| Test counts, review process, Codex rules | Testing and Review |
| AI providers, models, key detection or storage | AI Providers |
| Astro version or config | Astro |
| Preact version or patterns | Preact |
| Uptime checks, dashboards, logs | Grafana |
| robots.txt, sitemaps, llms.txt, SEO copy, AI crawlers | SEO and AI Crawlers |
| The GitHub to GitLab backup pipeline, its tokens | GitLab Backup |
| Security audits and their findings | Security Audit Skill |

A change in one app often also makes a cross-app doc stale (for example a new app changes the Website doc and the Shared doc's usage diagram). Check those too.

## How to update

1. **Load the docs skill** (`anthropic-skills:docs`) and follow the docs connector instructions. Read the doc with the docs `read` tool (never web-fetch a claude.ai artifact link).
2. **Gather facts from the code, the merged PR and your notes**, never from guesswork: numbers (test counts, limits, versions, namespaces), names and dates. Count files with `find ... -name '*.test.*' | wc -l`, not `ls`.
3. **Edit only what is stale**, in the doc's existing voice: short sentences, plain words, no jargon unexplained, no em dashes (scan every new text for the em dash character, U+2014, before sending). Prefer one `update` per section.
4. **Byline**: set the as-of date chip to today (replace the byline block by id with `ifHash`/`ifRev` from the read; keep the date and the user mention chips, nothing else).
5. **Diagrams**: if a label, box or arrow is now wrong, edit the widget (`engine: "widget"`, text by id), then take a screenshot `read` to check it renders cleanly.
6. **Never put secrets in a doc.** Naming a secret is fine; its value is not.
7. **Report** in one line per doc: what changed and the link. If several changes shipped in one session, update each doc once at the end with all of them.

## Docs connector gotchas (learned the hard way)

- A `replace` with `"as":"text"` inserts markdown literally (links, backticks show as raw text): use `"as":"markdown"` for anything with formatting.
- Search payloads take `pattern`, not `query`.
- New table rows: insert `"as":"blocks"` with a `row` of `cell` elements at `side: "end"` of the **table** id (inserting against a row id fails with a shape mismatch).
- Widget source reads take no payload; read with `engine: "widget"`.
- Re-read the doc after edits that move blocks; ids and hashes change.

## After the update

- If you created or found a doc not in the links list, add it there.
- If the change made a doc you do not own wrong (another app's), update it too or say which one is stale.
