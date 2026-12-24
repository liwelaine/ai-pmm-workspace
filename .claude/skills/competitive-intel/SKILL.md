---
name: competitive-intel
description: Research a named competitor for this workspace and save a dated, sourced profile plus ledger claims. Use for competitor profiles, positioning comparisons or "what does Punchh say about X". Not for rep-facing battlecards (sales-enablement).
license: Adapted from MIT and Apache-2.0 sources; see THIRD_PARTY.md
---

# Competitive intel

Produce a profile a skeptical reader could check line by line.

## Steps

1. **Confirm the competitor.** If none is named, ask. Do not guess.
2. **Read what exists:** `knowledge/competitors/` and competitor claims in `knowledge/claims.json`. Reuse claims that have not expired.
3. **Research with `research-agent`.** Give it the competitor, the questions and the pages already read. Prefer the competitor's own product, pricing, documentation and release pages.
4. **Add claims** to the ledger with exact quotes. Set `expires_on` to 90 days after `checked_on`. Use `company-reported` unless an independent source confirms the fact.
5. **Run** `python3 scripts/verify_sources.py CLAIM-ID ...`. If a quote is not found, fix it from the page or remove the claim.
6. **Update** `knowledge/competitors/<name>.md`. If the person wants a shareable document, write a `competitor-profile` draft marked `internal`.

## Keep three layers apart

| Layer | Write | Example |
|---|---|---|
| Observed | What the source says, with a claim ID | "Paytronix reports 1,800 brands" |
| Inferred | Your reading, with confidence | "Low confidence: may be merging brands" |
| Implication | A question for our team | "Should reps prepare for both names?" |

## Rules

- "Not observed on [pages] as of [date]" is the strongest negative statement allowed.
- No public price does not mean expensive, cheap or free.
- Never state why a competitor did something unless it said so.
- Record strengths as carefully as gaps.
- If two sources disagree, set the claim to `conflicted` and explain in `notes`.

## Profile sections

Checked date and pages read; positioning; audience; product and integrations; pricing; reported proof; conflicts; not observed; not read; inferences; implications.

For a comparison, use the same dimensions for every company: headline, buyer, main products, integrations, pricing visibility and reported proof. Write "not checked" in empty cells.
