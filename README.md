# AI Product Marketing workspace

A Claude Code project for B2B SaaS product marketing. Every claim in a draft points to a recorded source, and a person must approve anything before it is released or published.

> **Unofficial demo.** It uses short excerpts from the public websites of Thanx, Punchh and Paytronix. None of them commissioned, reviewed or approved it. The brand guide and messaging are drafts, not Thanx's own.

It is tested but not proven for production use. See [TEST_REPORT.md](TEST_REPORT.md).

## Start

You need Claude Code, Python 3 (automatic tests pass on 3.9 and 3.13) and `curl`. Nothing else is installed.

1. On a Mac, double-click `start.command`. It runs the automatic tests, then opens Claude Code in this folder. Or open a terminal in this folder and run `claude`. Accept the prompt to trust the folder: the safety hooks do not run until you do, or if Claude was started from another folder.
2. Run `/hooks` and check that the project's hooks are listed.
3. Ask for something, for example: "Write a Punchh battlecard for our sales reps."

Use this folder as the session's only project. Some cloud sessions with several repositories do not load project hooks.

## See it in a browser

Double-click `open-ui.command` on a Mac, or run `python3 ui/app.py`. It opens a page on your own computer where you can:

- **Read drafts** and select any number to see the source quote, its limits and who still has to approve it
- **Search claims** by company, status or word
- **Check your own text** with the same rules Claude's drafts must pass

The page only reads the project. Writing drafts, approving claims and releasing still happen in Claude Code. Reload the page to see new drafts.

To share a read-only copy, run `python3 ui/app.py --export docs/index.html`. It includes every draft and claim, internal ones too, so read it before you share it. The page loads its fonts from Google Fonts and falls back to your computer's fonts when offline.

## What is inside

| Part | Where | Purpose |
|---|---|---|
| 7 skills | `.claude/skills/` | competitive-intel, case-study, release-notes, sales-enablement, content-qa, seo-aeo, lifecycle-campaign |
| 3 agents | `.claude/agents/` | research-agent finds sources, editor-agent improves wording, fact-checker-agent gives a pass or fail |
| Knowledge | `knowledge/` | Claim ledger, product, customer, competitor, brand and messaging files |
| Checks | `scripts/`, `.claude/hooks/` | Automatic checks, release and publishing controls |
| Browser view | `ui/`, `docs/index.html` | Local page for reading and checking; read-only copy for sharing |
| Examples | `content/drafts/example-*.md` | One draft from each writing skill, corrected after fact-checking. Not approved |
| QA records | `qa/` | Reports, fact-check results, error log, proposed improvements |

## From request to published

1. A skill writes a draft in `content/drafts/`. Script checks run on every save.
2. `editor-agent` improves the wording.
3. `fact-checker-agent` compares each claim with its source. Any later edit cancels the pass.
4. **You** approve the claims the draft uses.
5. You ask Claude to release it. The release is refused if anything above is missing. Otherwise Claude Code asks you to confirm.
6. Publishing is separate. A connector may only send text that matches a released file, and Claude Code asks you again.

## What only you can do

In `knowledge/claims.json`:

- Set a claim's `status` to `approved` once you accept the source and wording.
- Set a customer claim's `permission` to `granted` once you hold written permission.
- Resolve a `conflicted` claim. The open conflicts are listed in `knowledge/customers/evidence.md` and `knowledge/competitors/paytronix.md`.

Also review `knowledge/brand/`, and move wording you accept from `knowledge/messaging/draft.md` to `approved.md`.

You can edit these files yourself, or ask Claude to and confirm its prompt.

## Useful commands

| Command | What it does |
|---|---|
| `python3 scripts/pmm_qa.py content/drafts/<name>.md` | Check a draft |
| `python3 scripts/verify_sources.py` | Check that recorded quotes are still on their web pages |
| `python3 scripts/improve.py` | Turn logged errors into proposed improvements |
| `python3 -m unittest discover tests` | Run the automatic tests |
| `python3 tests/live.py workflow` | Run real Claude sessions as tests. Uses your model allowance |

## Limits to know

- **The guard catches mistakes, not a determined bypass.** It reads the text of shell commands, so a separate script could get around it. Keep publishing passwords and connectors out of this project unless you need them.
- **The guard sometimes blocks harmless commands** that mention a protected file. Claude should use its file tools instead.
- **"Found" is not "true".** The source check only shows that the words are on the page. Most of the ledger is vendor marketing.
- **PDFs are not checked automatically.** The source check reports `not-found` for `SONNYS-DIGITAL`, whose quote is from a PDF read by hand. Other limits found in PDFs are in each claim's `notes`.
- **Editing a claim's notes does not cancel an earlier fact-check.** Run the fact-checker again after changing the ledger.

Sources and licenses for adapted material are in [THIRD_PARTY.md](THIRD_PARTY.md).
