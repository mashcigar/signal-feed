"""signal feed: companies that just raised money and are hiring for go-to-market work.

    python3 feed.py              read new filings, refresh job boards, rebuild the page
    python3 feed.py --days 14    look further back for filings (first run, or after a gap)
    python3 feed.py --offline    rebuild the page from the stored ledger, no network
"""

import argparse
from datetime import date, datetime, timedelta, timezone

import boards
import config
import edgar
import render
import resolve
import score
import store


def ingest(ledger, days, today, stats):
    accounts, fetched = ledger["accounts"], 0
    for back in range(days, 0, -1):
        day = today - timedelta(days=back)
        if day.weekday() >= 5 or day.isoformat() in ledger["indexes_read"]:
            continue
        status, rows = edgar.read_index(day)
        if status != 200:
            stats["indexes_missing"] += 1   # a holiday, or not published yet; tried again next run
            continue
        complete = True
        for row in rows:
            stats["form_d_listed"] += 1
            known = accounts.get(row["cik"])
            if known and known["filing"]["accession"] == row["accession"]:
                continue
            if edgar.looks_like_fund(row["name"]):
                stats["skipped_fund_name"] += 1
                continue
            if fetched >= config.MAX_FILINGS_PER_RUN:
                complete = False
                continue
            fetched += 1
            fields = edgar.read_filing(row)
            if fields is None:
                stats["filing_unreadable"] += 1
                complete = False
                continue
            kept, _ = edgar.keep(fields)
            if not kept:
                stats["skipped_industry"] += 1
                continue
            stats["filings_kept"] += 1
            filing = {k: row[k] for k in ("accession", "filed", "source", "view")}
            filing["read_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            filing["fields"] = fields
            if known:
                known["filing"] = filing
            else:
                accounts[row["cik"]] = {"cik": row["cik"], "name": fields["name"]["value"],
                                        "first_seen": today.isoformat(), "filing": filing, "jobs": {}}
        if complete:
            ledger["indexes_read"] = sorted(set(ledger["indexes_read"]) | {day.isoformat()})[-200:]


def merge_jobs(account, board, today, stats):
    old, new = account.get("jobs", {}), {}
    for job in board["jobs"]:
        if not score.tier(job["title"]):
            continue
        seen = old.get(job["url"], {}).get("first_seen")
        if not seen:
            stats["roles_opened"] += 1
        new[job["url"]] = {"title": job["title"], "location": job["location"], "remote": job["remote"],
                           "first_seen": seen or today.isoformat(), "source": board["source"],
                           "read_at": board["read_at"]}
    stats["roles_closed"] += len(set(old) - set(new))
    account["jobs"] = new
    account["board"]["open_roles"] = len(board["jobs"])
    account["board"]["checked"] = today.isoformat()


def _board_record(board, status, points, evidence):
    return {"status": status, "ats": board["ats"], "slug": board["slug"], "name": board["name"],
            "url": board["url"], "confidence": points, "evidence": evidence}


def probe(account):
    """Try every guessed name on every job board service. Returns (best, any_error)."""
    f = account["filing"]["fields"]
    best, any_error = None, False
    for slug, how in resolve.slug_candidates(account["name"]):
        for ats in boards.ATS:
            state, board = boards.read(ats, slug)
            if state == "error":
                any_error = True
            if state != "found":
                continue
            points, evidence = resolve.confidence(account["name"], f["city"]["value"], f["state"]["value"], how, board)
            if best is None or points > best[1]:
                best = (board, points, evidence)
        if best and best[1] >= 85:
            break
    return best, any_error


def resolve_boards(ledger, today, stats, rulings):
    for cik, account in ledger["accounts"].items():
        board = account.get("board")
        ruling = rulings.get(cik)
        if ruling == "reject":
            account["board"] = {"status": "none", "checked": today.isoformat(),
                                "evidence": ["a person rejected the match in overrides.json"]}
            account["jobs"] = {}
            continue
        if ruling and not (board and board.get("status") == "matched" and board.get("slug") == ruling["slug"]):
            state, found = boards.read(ruling["ats"], ruling["slug"])
            if state == "found":
                account["board"] = _board_record(found, "matched", 100, ["a person confirmed this board in overrides.json"])
                merge_jobs(account, found, today, stats)
            continue

        if board and board["status"] in ("matched", "review"):
            if board.get("checked") == today.isoformat():
                continue
            state, found = boards.read(board["ats"], board["slug"])
            if state == "found":
                merge_jobs(account, found, today, stats)
            elif state == "absent":
                account["board"] = {"status": "none", "checked": today.isoformat(),
                                    "evidence": [f"the {board['ats']} board {board['slug']!r} is gone"]}
                stats["roles_closed"] += len(account.get("jobs", {}))
                account["jobs"] = {}
            else:
                stats["board_errors"] += 1   # the roles on file stay as they were
            continue

        if board and board["status"] == "none":
            age = (today - date.fromisoformat(board["checked"])).days
            if age < config.REPROBE_AFTER_DAYS:
                continue
        stats["boards_probed"] += 1
        best, any_error = probe(account)
        if best and resolve.status(best[1]) != "rejected":
            found, points, evidence = best
            account["board"] = _board_record(found, resolve.status(points), points, evidence)
            merge_jobs(account, found, today, stats)
            stats["boards_" + account["board"]["status"]] += 1
        elif any_error and not best:
            stats["board_errors"] += 1   # no record written, so the next run tries again
        else:
            account["board"] = {"status": "none", "checked": today.isoformat(), "evidence": []}
            if best:
                found, points, evidence = best
                account["board"]["evidence"] = [f"rejected {found['ats']} board {found['slug']!r} at {points} of 100"] + evidence


def expire(ledger, today, stats):
    for cik in list(ledger["accounts"]):
        age = (today - date.fromisoformat(ledger["accounts"][cik]["filing"]["filed"])).days
        if age > config.MAX_FILING_AGE_DAYS:
            del ledger["accounts"][cik]
            stats["expired"] += 1


def run(days=config.DEFAULT_DAYS, today=None, offline=False):
    today = today or datetime.now(timezone.utc).date()
    ledger = store.load()
    stats = dict.fromkeys(
        ["indexes_missing", "form_d_listed", "skipped_fund_name", "skipped_industry", "filing_unreadable",
         "filings_kept", "boards_probed", "boards_matched", "boards_review", "board_errors",
         "roles_opened", "roles_closed", "expired"], 0)
    if not offline:
        edgar.user_agent()   # stop before any request if the SEC contact is not set
        ingest(ledger, days, today, stats)
        resolve_boards(ledger, today, stats, store.overrides())
    expire(ledger, today, stats)
    feed = score.build_feed(ledger, today)
    stats.update(date=today.isoformat(), offline=offline, accounts=len(ledger["accounts"]),
                 leads=len(feed["leads"]), held=len(feed["review"]), watching=len(feed["watching"]))
    store.save(ledger)
    if not offline:
        store.log_run(stats)
    render.write(feed, stats)
    return feed, stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=config.DEFAULT_DAYS)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--today", type=date.fromisoformat, help=argparse.SUPPRESS)
    args = ap.parse_args()
    feed, stats = run(args.days, args.today, args.offline)
    print(f"{stats['date']}  filings listed {stats['form_d_listed']}  kept {stats['filings_kept']}  "
          f"boards probed {stats['boards_probed']}  matched {stats['boards_matched']}  held {stats['boards_review']}")
    print(f"tracking {stats['accounts']} companies: {stats['leads']} leads, {stats['held']} held for a person, "
          f"{stats['watching']} watching")
    for lead in feed["leads"][:10]:
        print(f"  {lead['score']:>3}  {lead['company']}  ({lead['roles'][0]['title']})")
