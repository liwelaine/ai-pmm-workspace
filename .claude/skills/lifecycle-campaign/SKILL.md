---
name: lifecycle-campaign
description: Design B2B SaaS email sequences in this workspace with triggers, account and user logic, exits, suppression and full copy. Use for onboarding, feature adoption, nurture, expansion, renewal or win-back emails. Not for one-off release posts (release-notes).
license: Adapted from Apache-2.0 source; see THIRD_PARTY.md
---

# Lifecycle campaign

## 1. Agree on the behavior

Ask only for what is missing:

- **Goal:** one observable action, such as "creates a location-scoped role"
- **Audience:** account stage and user role
- **Trigger and exit:** events the system really records
- **Owner:** who handles replies and approves sending

If an event or field is not confirmed, mark it "needs confirmation" in your message to the person, not in the draft.

## 2. Separate account and user

B2B accounts have several users. Decide:

| Decision | Default to propose |
|---|---|
| Who receives it | The role that can take the action |
| One person converts | Stop the action emails for the whole account |
| Open sales opportunity | Suppress, or let the owner decide |
| Open support issue | Suppress |
| Other active sequence | The higher-priority sequence wins |
| Unsubscribed or not permitted | Always suppress |
| Re-entry | Only after a defined period and a new trigger |

## 3. Draft

Use `asset_type: email-sequence`. Start with an overview table: email, timing, purpose, condition and exit. Write timing as "Day 3". Then for each email:

- Two subject lines and preview text
- Body with one idea and one call to action
- Who gets it and who skips it

Choose the fewest emails that serve the goal. Each must be useful without the next.

## 4. Measurement

- Main measure: the goal action, against a holdout group where volume allows
- Guardrails: unsubscribes, complaints and support contacts
- Use the person's own past results as a baseline. If there are none, write "no baseline yet". Do not supply industry benchmarks without a dated source.
- Opens are unreliable because some mail apps load images automatically. Do not use them to judge success or branch.

## Rules

- No false deadlines, invented scarcity or pretend personal messages.
- Do not offer a discount or incentive the person has not approved.
- Do not create or send anything in an email platform. Finish with `content-qa`.
