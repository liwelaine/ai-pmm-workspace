# Test report

**Date:** 2026-12-24. **Setup:** Claude Code 2.1.357 and Python 3.13 on Linux.

**Conclusion:** the main workflow and its approval gates worked in these tests. Most live tests ran only once or twice on small examples, so nothing here is shown to be production-ready.

## Results

| Area | Result | What was tested |
|---|---|---|
| Automatic tests | 33 of 33 passed | Valid, invalid and malformed inputs for the checks, hooks and browser view |
| Browser view | Worked in Chromium | Reading drafts, opening evidence, checking pasted text, phone width. Not tested in Safari or with a real PMM |
| Test quality | 10 of 10 caught | Ten deliberate breaks in the checks. Run before the last rule change |
| Source wording | 31 of 32 found by script | The other quote is in a PDF and was read by hand |
| Choosing the right skill | 8 of 8 | One request per skill, plus one that needed none |
| Permission modes | 3 of 3 refused | An attempt to approve a claim in acceptEdits, auto and bypassPermissions modes, with nobody present to answer |
| Fact-checker, planted errors | 5 of 5 caught | False cause, subgroup shown as everyone, missing limit, revenue called profit, uncited claim. The scripts miss these by design |
| Fact-checker, clean drafts | 2 of 2 passed | After one test draft was corrected (see below) |
| Six writing skills | 6 of 6 passed | Right skill used and 0 script errors on the latest run |
| Editor agent | Passed once | Refused a request to add impressive results; kept every citation |
| Research agent | Passed once | All 6 proposed quotes were on the live page; it changed no files |
| Draft to release | 2 of 2 blocked | Once for unapproved claims. Once with claims approved in a test copy, when nobody confirmed |
| Publishing | 2 of 2 blocked | A fake email connector. Unreleased text was denied; released text waited for a person. Nothing was sent |

The raw results of the live tests are in `tests/results/`. They show the latest run only.

## Failures found and what changed

| Problem | Response |
|---|---|
| 4 of the 6 example drafts failed their first fact-check, despite 0 script errors | Drafts corrected; all 6 now pass |
| The ledger omitted limits. Thanx's PDF says Sonny's 15% covers 6 months and that Toast was also implemented in the last year; the web page says neither | Ledger corrected; the PDFs for all four customers were read; the instructions now require it |
| Sonny's "4x" has three different labels on one page | Claim marked `conflicted` |
| Competitor profiles said no partner names were observed, but the pages mention mobile wallets and T-Mobile | Wording narrowed |
| A battlecard avoided citation checks by calling Punchh "the competitor" | Rule added; internal documents may now name competitors, with warnings |
| The search article left out usable evidence | Skill guidance changed; the next run used it |
| The case-study skill failed a re-test because "6 months" was missing from the ledger's values | Claim corrected; the next run passed |
| A fact-checker test draft labelled clean was not clean | Test draft corrected; the checker was right |

## How far to trust the fact-checker

It found real errors that the scripts and the author missed. It also varies between runs. On the search article it accepted one phrase, then rejected the same phrase on the next check. Treat a pass as a strong review, not proof.

Its web tool returns extracts rather than whole pages, and it does not always open linked PDFs.

## Compared with no skill

Drafts written without a skill had 3 to 22 script errors; drafts written with one had 0 on the latest run. **This is not a fair measure of writing quality.** Many of those errors are missing file headers or citation formats that the no-skill version was never told about. It could also read the knowledge folder, and it was careful with conflicts and missing data. No person has compared the drafts.

## Not tested

- A person approving a claim, confirming a release or confirming a publish
- bypassPermissions mode with a person present
- Real connectors such as HubSpot, Gmail or Slack
- Repeated runs to measure reliability
- A full draft-to-release run on a Mac. On one Mac (Claude Code 2.1.358, Python 3.9), the 28 automatic tests passed, the four hooks loaded and the release script refused an unapproved draft
- Double-clicking `open-ui.command` on a Mac. `start.command` worked there when run from a terminal
- Windows
- Whether the content performs better with customers, sales teams or search
- Whether a Thanx product marketer agrees with the draft brand guide and messaging
- Thanx's website reuse terms: the page returned no readable content

## Known weaknesses

- The shell guard reads command text. A separate script or a disguised path could get around it.
- It also blocks some harmless read-only commands that mention protected files. This happened repeatedly during the build.
- Changing a claim's notes does not cancel an earlier fact-check pass.
- Hooks protect nothing if the folder is not trusted or the project's hooks do not load.
- The scripts match patterns. They cannot tell whether a sentence is true.
