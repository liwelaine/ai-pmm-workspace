---
title: Location-scoped roles setup sequence for admins
asset_type: email-sequence
audience: external
---

# Location-scoped roles: admin email sequence

## Sequence overview

**Goal:** an admin creates a custom role and scopes it to specific locations.

**Audience:** dashboard admins at multi-location restaurant brands whose account has no location-scoped role.

**Trigger:** the account has access to role-based permissions and has no location-scoped role.

**Exit for the whole account:** any admin creates a location-scoped role.

| Email | Timing | Purpose | Condition to send | Exit |
|---|---|---|---|---|
| Email 1 | Day 0 | Introduce the option | Account meets the trigger | Role created or unsubscribed |
| Email 2 | Day 4 | Help the admin plan who needs which access | No location-scoped role yet | Role created or unsubscribed |
| Email 3 | Day 10 | Answer the worry about changing current access | No location-scoped role yet | Sequence ends |

**Suppress:** unsubscribed or unpermitted contacts, accounts with an open support issue, and accounts with an open sales opportunity unless its owner allows the send. A higher-priority active sequence wins. An account does not re-enter without a new trigger and an agreed waiting period.

## Email 1: introduce the option

**Who gets it:** admins at accounts that meet the trigger.

**Who skips it:** anyone covered by the suppression rules.

**Subject line A:** Set dashboard access by location

**Subject line B:** Who on your team should see which locations?

**Preview text:** Create a custom role and scope it to the locations you choose.

**Body:**

Hi there,

Thanx says you can create custom dashboard roles and scope them to specific locations [C:THX-ROLES].

Start with one person whose work covers particular locations. Create a role for that job, then choose the locations it applies to.

**Call to action:** Create a location-scoped role

## Email 2: plan the role

**Who gets it:** admins at accounts that still have no location-scoped role.

**Who skips it:** accounts that have created one, and anyone covered by the suppression rules.

**Subject line A:** Plan your location roles before you build them

**Subject line B:** A short worksheet for dashboard access

**Preview text:** Answer three questions, then create the role.

**Body:**

Hi there,

Before you create a role, write down the answers to these questions:

- Who needs dashboard access?
- Which locations does each person work with?
- What does each person need to do there?

People with the same answers can be grouped into one role. Thanx describes custom roles as a way to set the level of access for each person and scope it to specific locations [C:THX-ROLES].

**Call to action:** Build your first role

## Email 3: check current access

**Who gets it:** admins at accounts that still have no location-scoped role.

**Who skips it:** accounts that have created one, and anyone covered by the suppression rules.

**Subject line A:** Your team's current access after the roles launch

**Subject line B:** Review who can see what in your dashboard

**Preview text:** Existing access carried over at launch, so review it when you are ready.

**Body:**

Hi there,

Thanx's April 2026 release notes say everyone then in the dashboard kept their existing access at launch [C:THX-ROLES-KEEP].

That makes this a good time to review your user list. Pick anyone whose job is tied to particular locations, and decide whether a location-scoped role fits them better.

**Call to action:** Review access and create a role

## Measurement

**Main measure:** share of eligible accounts that create a location-scoped role, compared with a holdout group where volume allows.

**Guardrails:** unsubscribes, spam complaints and support contacts about access.

**Expected open rates:** no baseline yet. The knowledge folder holds no past email results and no dated industry benchmark, so this plan gives no expected figure for any of the emails. Opens are also unreliable because some mail apps load images automatically, so they are not used to judge success or to branch the sequence.
