---
name: content-qa
description: Run this workspace's full QA on a marketing draft - sources, numbers, unsupported claims, brand voice, fact-check, error log and improvement proposals. Use when asked to review, check, QA, approve or release a draft, and after any other skill here finishes one.
license: Adapted from Apache-2.0 source; see THIRD_PARTY.md
---

# Content QA

Report problems plainly. Never weaken a check or change evidence so that a draft passes.

## Order

1. **Script checks:** `python3 scripts/pmm_qa.py content/drafts/<name>.md`
   Fix errors by correcting or cutting the text.
2. **Source check:** `python3 scripts/verify_sources.py <claim IDs in the draft>`
   "found" means the words are on the page, not that they are true. If "not-found", stop and tell the person.
3. **Brand and clarity:** ask `editor-agent` to edit the draft. Read its summary.
4. **Fact-check last:** ask `fact-checker-agent` to review the draft path. Give it only the path, not your opinion. A hook records its verdict for that exact version. Any later edit requires a new fact-check.
5. **Fix and repeat** steps 1 and 4, at most twice. Then report what remains.
6. **Improvements:** `python3 scripts/improve.py`, then summarize any repeated pattern.

## What each layer can and cannot catch

| Layer | Catches | Misses |
|---|---|---|
| Script | Missing citations, wrong figures, altered quotes, expired or conflicted sources, risky words | Misleading but correctly cited wording |
| Fact-checker | Overstated meaning, missing context, subgroup or cause errors | Whether the vendor's data is true |
| Person | Truth, permission, legal and strategic judgment | |

## Report

- **Decision:** needs changes, ready for a person's review, or blocked
- **Must fix:** line, problem, correction
- **Release blockers:** approvals and permissions needed, and from whom
- **Warnings**
- **Not checked:** say so explicitly

"Ready for a person's review" is the best result you can give. Do not say approved, compliant or production-ready.

## Release

Only if the person asks, run `python3 scripts/promote.py content/drafts/<name>.md` as a single command. They will be asked to confirm. Releasing writes a clean copy to `content/approved/`; it does not publish it.
