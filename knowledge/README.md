# Shared knowledge

| Folder or file | Holds | Who changes it |
|---|---|---|
| `claims.json` | Every usable fact, with its source | Claude adds; a person approves |
| `product/` | What the product does, and limits | Claude proposes |
| `customers/` | Evidence, permission and gaps | Claude proposes; a person confirms permission |
| `competitors/` | Dated profiles | Claude proposes |
| `brand/` | Voice guide and checked terms | A person |
| `messaging/` | Draft and approved messaging | A person approves |

Documents in these folders explain the facts. `claims.json` is the only place drafts cite.

## Claim fields

| Field | Meaning |
|---|---|
| `id` | Capitals, digits and hyphens. Cited as `[C:ID]` |
| `kind` | product, customer, competitor, company or messaging |
| `values` | Every figure a draft may use. Each must appear in `quote` |
| `quote` | Exact source wording, including the group, comparison and dates that limit it |
| `source_url` | Public https page, or a file in this project. Also read any PDF the page links to: it may state limits the page omits. Record those in `notes` |
| `checked_on`, `expires_on` | Last read, and when it must be read again |
| `permission` | `granted`, `not-requested` or `not-required` |
| `status` | See below |

| Status | Meaning |
|---|---|
| `company-reported` | The company says so in its own material |
| `verified` | Confirmed by a source independent of the company |
| `approved` | A person cleared it for external use |
| `conflicted` | Sources disagree; drafts cannot use it |
| `rejected` | Do not use |

Competitor claims expire after 90 days here and other claims after about six months. Those periods are working defaults; change them to suit your review cycle.
