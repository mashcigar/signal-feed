"""Scores each matched account for the job-lead view and builds the feed. See rubric.md."""

import re
from datetime import date

import config

_ROLE = {tier: [re.compile(p, re.I) for p in pats] for tier, pats in config.ROLE_PATTERNS.items()}


def tier(title):
    if config.ROLE_EXCLUDE.search(title):
        return None
    for t in ("A", "B", "C"):
        if any(p.search(title) for p in _ROLE[t]):
            return t
    return None


def amount(filing):
    f = filing["fields"]
    return f["amount_sold"]["value"] or f["amount_offered"]["value"]


def score(account, today):
    """Returns (total, parts, roles). Parts is the list of (dimension, points, why)."""
    filing, jobs = account["filing"], account.get("jobs", {})
    roles = sorted(
        ({"tier": tier(j["title"]), "url": url, **j} for url, j in jobs.items() if tier(j["title"])),
        key=lambda r: (r["tier"], r["title"]),
    )
    parts = []

    best = roles[0]["tier"] if roles else None
    parts.append(("role fit", config.ROLE_POINTS.get(best, 0),
                  f"best open role is tier {best}: {roles[0]['title']}" if best else "no matching role"))

    age = (today - date.fromisoformat(filing["filed"])).days
    recency = round(config.RECENCY_POINTS * max(0, 1 - age / config.RECENCY_WINDOW_DAYS))
    parts.append(("funding recency", recency, f"Form D filed {age} days ago"))

    raised = amount(filing)
    size = next((pts for floor, pts in config.SIZE_BANDS if raised and raised >= floor), 0)
    parts.append(("round size", size, f"${raised:,} on the filing" if raised else "amount not stated"))

    close = [r for r in roles if r["tier"] in "AB" and (r["remote"] or config.HOME.search(r["location"]))]
    parts.append(("location fit", config.LOCATION_POINTS if close else 0,
                  f"{close[0]['title']} is remote or local" if close else "no tier A or B role is remote or local"))

    conf = account["board"]["confidence"]
    parts.append(("match confidence", round(config.CONFIDENCE_POINTS * conf / 100), f"board match scored {conf} of 100"))

    return sum(p for _, p, _ in parts), parts, roles


def build_feed(ledger, today):
    leads, watching, review = [], [], []
    for account in ledger["accounts"].values():
        board = account.get("board") or {}
        base = {
            "cik": account["cik"],
            "company": account["name"],
            "filing": account["filing"],
            "raised": amount(account["filing"]),
            "board": {k: board.get(k) for k in ("ats", "slug", "name", "url", "confidence", "evidence", "checked")},
        }
        if board.get("status") == "review":
            review.append({**base, "open_roles": len(account.get("jobs", {}))})
            continue
        if board.get("status") != "matched":
            continue
        total, parts, roles = score(account, today)
        entry = {**base, "score": total,
                 "parts": [{"dimension": d, "points": p, "why": w} for d, p, w in parts],
                 "roles": roles}
        if any(r["tier"] in "AB" for r in roles):
            leads.append(entry)
        else:
            watching.append(entry)
    leads.sort(key=lambda e: (-e["score"], e["company"]))
    watching.sort(key=lambda e: (-e["score"], e["company"]))
    review.sort(key=lambda e: (-e["board"]["confidence"], e["company"]))
    return {"leads": leads, "watching": watching, "review": review}
