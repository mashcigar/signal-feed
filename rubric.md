# The rubric

This file says in plain words how a company earns its score. The numbers live in `config.py`.
If you disagree with a weight, change it there and here.

The question the score answers is narrow: **is this a company I should apply to this week?**
It is a ranking of job leads. It is not a judgment of the company.

## Who gets scored

A company is scored only after three things are true.

1. It filed a new Form D with the SEC in the last 120 days. A Form D is the notice a company
   files after it sells securities in a private round.
2. The filing puts it in an industry group I kept (technology, telecommunications, business
   services and two "other" groups), and the round is $500,000 or more. Investment funds and
   real estate vehicles are dropped.
3. A public job board was matched to it with a confidence of 70 or more out of 100.

## The score, 100 points

| Dimension | Points | How it is earned |
|---|---|---|
| Role fit | 40 | The best open role decides. Tier A earns 40, tier B earns 25, tier C earns 10. |
| Funding recency | 25 | 25 on the day the Form D is filed, falling in a straight line to 0 at 90 days. |
| Round size | 15 | $20M or more earns 15. $5M or more earns 12. $1M or more earns 8. Any stated amount earns 4. |
| Location fit | 10 | A tier A or B role is remote, or is in or near Cincinnati, Ohio. |
| Match confidence | 10 | One point for every ten points of match confidence. |

**Tier A** is the work itself: go-to-market (GTM) engineer, revenue operations, growth or
marketing engineer, sales or revenue systems, sales or marketing automation.

**Tier B** is adjacent work: sales, marketing or business operations, solutions engineer, sales
engineer, forward-deployed engineer, customer relationship management (CRM) roles, automation
engineer, AI engineer.

**Tier C** is evidence that the company is building a go-to-market team at all: account
executive, sales, marketing, customer success, business development, partnerships, growth.

A company appears under **Leads** only if it has a tier A or tier B role open. A matched company
with only tier C roles, or none, appears under **Watching**.

## The match confidence, 100 points

The SEC and the job boards share no identifier, so the match is scored on evidence.

| Evidence | Points |
|---|---|
| The board's short name is the whole issuer name | +50 |
| The board's short name is the issuer name minus its last word (for example "AI" or "Labs") | +25 |
| The board states its own company name, and it is the same name | +35 |
| The board states its own company name, and it partly matches | +20 |
| The board states its own company name, and it is a different name | -40 |
| A role is located in the city on the filing | +20 |
| A role is located in the state on the filing | +10 |
| The issuer name is eight characters or longer | +10 |
| The board's short name is four characters or fewer | -10 |

70 or more is a match. From 40 to 69 the company is **held for a person** and is not ranked.
Below 40 the board is rejected and the reason is kept in the ledger.

## What these signals do not prove

- A Form D proves that securities were sold. It does not say the money was venture capital,
  and the amount on the form can be only part of a round.
- A job posting proves that a role was listed today. It does not prove the role is funded or
  still open.
- A name match is not an identity. That is why a middle band exists and a person rules on it.
