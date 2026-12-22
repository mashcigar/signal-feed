# signal feed

A daily feed of companies that just raised money and are hiring for go-to-market work.

I built it to run my own job search. Every morning it reads two public sources, joins them, and
ranks what it finds. It uses the Python standard library only. There are no dependencies and no
paid data.

```
python3 feed.py
```

## What it does

```
  SEC Form D filings  ->  keep operating companies  ->  find each one's job board  ->  score  ->  page
```

1. **Money.** It reads the SEC's daily index for new Form D filings. A Form D is the notice a
   company files after it sells securities in a private round. Funds and real estate vehicles
   are dropped, first by name and then by the industry group stated on the filing.
2. **Intent.** For each company that is left, it looks for a public job board on Greenhouse,
   Lever or Ashby and reads the open roles.
3. **Matching.** The two sources share no identifier. The SEC knows a company by its legal name.
   A job board knows it by a short name the company chose. `resolve.py` guesses the short name,
   then scores every board that answers on evidence: the name, what the board calls itself, and
   whether a role sits in the city on the filing.
4. **Scoring.** `rubric.md` says how a company earns its score. It is a file you can read and
   argue with.
5. **Output.** `docs/index.html` is the ranked page. `docs/feed.json` is the same data for a
   program.

It sends nothing. There is no outreach step and no credential for one.

## The part worth looking at

**A plausible match is not a match.** A job board named `ramp` answers for any company whose
legal name starts with "Ramp". The matcher scores each candidate from 0 to 100 and writes down
every point it gave and why. A score of 70 or more is treated as a match. A score from 40 to 69
is **held for a person**: the company appears on the page with its evidence, and it is not
ranked until a person rules in `overrides.json`. I would rather show a short list I can defend
than a long one I cannot.

**Every field keeps its source.** A value read from a filing is stored next to the exact text
it came from, the address of the document, and the time it was read. A role is stored with the
address of the board that listed it. The page links each lead back to its filing.

**Signals expire.** A filing older than 120 days is dropped. Roles are read again on every run,
so a role that closes leaves the page the next day. The funding points fall to zero over 90
days, so an old round cannot hold a company at the top.

**An outage is not a closure.** If a job board does not answer, the roles on file stay as they
were and the run records an error. Roles are removed only when the board answers and the role
is gone.

**The ledger is committed.** `state/ledger.json` is the feed's memory. A scheduled GitHub Action
runs the feed every day and commits what changed, so the history of this repository is the
history of the data.

## Running it

The SEC requires automated readers to declare a contact email. The feed reads it from the
environment and stops without it. It is never written in this repository.

```
export SEC_CONTACT=you@example.com
python3 feed.py --days 14     # the first run looks two weeks back
python3 feed.py               # a daily run
python3 feed.py --offline     # rebuild the page from the ledger, no network
python3 test_feed.py          # the tests, no network
```

## Limits, stated plainly

- **The matcher misses companies whose brand differs from their legal name.** "Ramp Business
  Corporation" does not find a board named `ramp`. Those companies are silently absent, which
  is the safe direction to fail.
- **Three job board services are covered.** A company that hires through its own site, or
  through another service, is not found.
- **A Form D is a proxy.** It proves that securities were sold. It does not prove a venture
  round, and the amount can be part of a larger one.
- **Role tiers are title matching.** `config.py` lists the patterns. A title can mislead.
- **The location preference is mine.** Remote or Cincinnati, Ohio earns the location points.
  Change `HOME` in `config.py` for yours.
- **One user, one machine.** There is no access control because there is nothing private here.

## Files

```
  feed.py         the run: read filings, find boards, refresh roles, expire, score, render
  edgar.py        the SEC daily index and Form D reader
  boards.py       Greenhouse, Lever and Ashby readers
  resolve.py      matching a filer to a job board, with evidence
  score.py        the rubric in code
  render.py       the page and the JSON feed
  config.py       every number and pattern
  rubric.md       the rubric in words
  overrides.json  a person's rulings on held matches
  state/          the ledger and the run log
  docs/           the page and the feed
```

This is the companion to [signal chain](https://github.com/mashcigar/signal-chain). Signal chain
is one research run that stops and waits for a person. This is a standing feed that joins two
sources and never stops.
