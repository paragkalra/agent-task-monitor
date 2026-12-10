---
name: vibistic-seo-cards-sync
description: 'Keep each Vibistic app''s SEO feature cards ("What Vibistic <App> does"), its search Q&A, home title and description, JSON-LD and llms.txt in step with what the app really does. Use whenever a user-visible feature is added, removed or changed in a vibistic-hq app (in the same PR, before merging), whenever a change makes an existing card or answer false, and when asked to review or refresh the apps'' SEO cards. Every claim must match the code.'
---

# Vibistic SEO cards sync

Since 2026-11-07 every Vibistic app has server-readable SEO content so search engines and AI chatbots can find and describe it: a "What Vibistic <App> does" section of feature cards, often a Q&A, a home title and description, JSON-LD built from the same text, and `public/llms.txt` (since 2026-11-09). A new feature nobody can find through search is half shipped; a card that overclaims is worse than none. This skill keeps them true and current.

## When it applies

- **In the PR that ships a user-visible feature**, before merging (so the claim tests and the Codex review cover the copy). This is part of implementing the feature, not a later chore.
- **Whenever a change makes a card, answer, title or description false**, even a small behavior change (for example a filter that now keeps more jobs).
- On request: a review of all apps since a date.

**Add or change a card when:** the feature is something people would search for or ask a chatbot about (a capability, a data source, a free tool, a privacy property), or an existing card no longer describes the app. **Leave the cards alone for:** styling, layout, spacing, refactors, internal names, small polish. Say in one line that the check happened and nothing was needed.

Prefer extending an existing card over adding one when the feature belongs to it; keep each app at roughly 7 to 12 cards so the section stays readable. Add a Q&A entry when the feature answers a question people actually type ("Does it show salaries?", "What is an ESPP price?").

## Where the cards live

| App | Repo (vibistic-hq) | Cards and Q&A | Claim tests |
|---|---|---|---|
| JobHunter | vibistic-shortlist | `src/lib/seo-content.ts` (FEATURES, QUESTIONS, HOME_TITLE, HOME_DESCRIPTION, JSON-LD) | `tests/seo-content.test.ts` |
| Stocks | vibistic-stocks | `src/lib/seo-content.ts` (FEATURES, QUESTIONS, ...) | `tests/seo-content.test.ts` |
| Circuits | vibistic-circuits (branch master, Vite SPA) | `src/lib/seo-content.ts`, written into index.html by `src/lib/seo-plugin.ts` | tests beside them in `src/lib/` |
| Learn | subject-guide | `src/lib/seo-content.ts` | `tests/seo-content.test.ts` |
| Classroom | vibistic-classroom | `src/lib/seo-content.ts` | `tests/seo-content.test.ts` |
| Passport | passport-renewal | `src/lib/seo-content.ts` (features come from FEATURES.md) | `tests/seo-content.test.ts` |
| Visa | visa-application | `src/lib/seo-content.ts` (features come from FEATURES.md) | `tests/seo-content.test.ts` |
| TL;DR | vibistic-tldr | `src/lib/seo-content.ts` (title, description, JSON-LD; the home "cards" are the source registry) | `tests/seo-content.test.ts` |

Every app also has `public/llms.txt`: its one-line summary (the `>` line) should name the app's headline capabilities; update it when a feature is big enough to belong there. vibistic.com's card for the app (`vibistic-website/src/lib/showcase-apps.ts`) has its own blurb and keywords: check it when a headline feature changes.

## How to write them

1. **Read the code, not the PR title.** Every sentence must be true of the shipped behavior, including its limits. Name the condition when there is one ("with your own free Alpaca key", "where the job board publishes it").
2. **Plain words people search with**, short sentences, no em dashes (scan for the em dash character, U+2014). Lead the card title with the capability ("Pay ranges where the company publishes them").
3. **No overclaims.** Lessons from the 2026-11-07 Codex rounds:
   - Never promise what an AI will reply; only the input guard is real.
   - Say exactly what is checked (TL;DR: each point's supporting quote, not the AI's wording).
   - Estimates are labeled estimates; missing data is "may or may not", never "no".
   - Never call Vibistic's checklists "official": they are built from official sources.
   - Only count things that are fixed (no question counts where exams vary).
4. **App rules still apply in SEO copy:** Stocks never uses buy/sell or advice wording, not even negated; JobHunter may say "jobs" but never "Vibistic Jobs" or a page called "Jobs" (`tests/naming.test.ts`); Learn, Classroom and Circuits never promise grading or certificates beyond what the code awards.
5. **Keep the JSON-LD and the visible text the same** (they are built from one source; do not hand-edit generated JSON-LD).
6. **Title at most about 65 characters, description at most 160.**

## Process

1. Decide whether the change needs a card, an edit, a Q&A or nothing (see above).
2. Edit `seo-content.ts` (and FEATURES.md for Visa and Passport) and `llms.txt` if needed.
3. Add or update the claim test so the new sentence is pinned to the code it describes (the existing tests show the pattern: assert the constant, flag or behavior the copy relies on).
4. Run the suite; build; check the rendered home page in a real browser (the section is server-rendered: view source or fetch the HTML and parse it with an HTML parser, not grep).
5. Ask Codex, as part of the PR review, to check every new sentence against the code for overclaims.
6. After deploy, confirm the live HTML carries the new text.

## After shipping

If the feature also changed a How It Works doc, `vibistic-docs-sync` covers that; the two skills run side by side.
