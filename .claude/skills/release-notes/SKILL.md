---
name: release-notes
description: Turn documented product changes into customer-facing B2B SaaS release notes in this workspace, with availability and limits. Use for release notes, product update posts, changelogs or feature announcements. Not for launch email sequences (lifecycle-campaign).
license: Adapted from MIT source; see THIRD_PARTY.md
---

# Release notes

## Steps

1. **Collect the evidence:** `knowledge/product/` and product claims. For a new release, record claims from the release source first.
2. **Confirm each change is available to customers.** If a change is in beta, behind a flag or partly rolled out, say so. If availability is not recorded, list it as a question; do not write "available now".
3. **Translate each change** into one line: "You can now ___" or "___ no longer ___". If neither works, leave it out.
4. **Order by reader impact:**

| Level | Typical change | Treatment |
|---|---|---|
| Major | New capability or changed workflow | Own section |
| Medium | New integration or report | Short section |
| Minor | Fixes and small settings | One batched list |

5. **Draft** with `asset_type: release-notes`, then use `content-qa`.

## Each feature section

- **Heading:** what changed, in sentence case
- **What you can do now:** one or two cited sentences
- **Who it helps:** a role and a task, written as an example and not as a result
- **What to know:** limits, defaults, setup and effect on existing users
- **Next step:** documentation or the dashboard location, only if recorded

## Rules

- Describe what the feature does. Do not predict sales, retention or time savings.
- Use a number only if the release evidence contains it.
- Include every recorded limit. A report whose accuracy depends on setup must say so.
- After drafting, list existing claims or pages this release may have made wrong.
