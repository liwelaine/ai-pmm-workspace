---
name: seo-aeo
description: Plan, write or review a page for search engines and AI answers (SEO, AEO, GEO) in this workspace. Use for search briefs, comparison or FAQ pages, metadata, or "why does AI not cite us". Not for general draft review (content-qa).
license: Adapted from MIT source; see THIRD_PARTY.md
---

# SEO and AEO

Write one page that serves people. Do not make a separate version for AI systems.

## 1. Brief

- **Reader and decision:** who is asking, and what they will do next
- **Main question**, plus three to six related questions
- **Data used:** search volume, rankings and AI visibility only from a connected tool or supplied file, with its date. Otherwise write "not measured". Never estimate.
- **What we can add:** a fact or explanation competing pages do not have
- **Evidence:** claim IDs available, and gaps

## 2. Draft

Use `asset_type: seo-article`, with a `description` under 160 characters in the front matter.

- Answer the main question in the first paragraph.
- Use headings that match real questions.
- Make each section understandable alone, in ordinary paragraphs.
- Use a table for comparisons and numbered steps for a process.
- Date facts that change.
- Put the claim ID with every figure, customer or competitor statement.
- Use the strongest relevant claims that are not conflicted, with their limits. General advice needs no citation if it states no checkable fact. Release approval comes later, so a missing approval is not a reason to omit evidence from a draft.
- Comparison pages follow the competitor rules in `CLAUDE.md` and say when the other product may suit better.

## 3. Page recommendations

After the draft, tell the person separately:

- Title tag, URL, internal links and author details needed
- Structured data that matches visible content. Treat it as page context, not a promised gain
- Which crawlers matter. Search, user-request and training crawlers have different purposes; check each vendor's current documentation

## 4. Measuring AI answers

One answer is an anecdote. Choose the prompts first, run each several times per platform, and report the rate with the count and date, such as "cited in 2 of 5 runs". Separate being cited from being recommended.

## Rules

- Never promise rankings, traffic or citations.
- Do not repeat platform statistics from memory; they change quickly. Find a current source or leave them out.
- Do not change a page's date without a real content change.
- No keyword stuffing, fake reviews or invented third-party mentions.

Finish with `content-qa`.
