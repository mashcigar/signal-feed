"""Writes docs/feed.json and docs/index.html. Every string on the page came from an outside
source, so every string is escaped and only https links are rendered as links."""

import json
from html import escape

import config

CSS = """
:root{--ink:#111;--ink-2:#333;--muted:#666;--rule:#e2e2e2;--link:#0b4f9e}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
.w{max-width:860px;margin:0 auto;padding:48px 24px 64px}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
h1{font-size:30px;line-height:1.15;letter-spacing:-.02em;margin:0 0 8px}
h2{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:0 0 14px}
section{margin-top:34px;padding-top:22px;border-top:1px solid var(--rule)}
.muted{color:var(--muted);font-size:14px}
.lead{display:grid;grid-template-columns:52px 1fr;gap:4px 14px;margin:0 0 22px}
.score{font-size:24px;font-weight:700;line-height:1.2;font-variant-numeric:tabular-nums}
.lead h3{font-size:17px;margin:0}
.lead ul{margin:6px 0;padding-left:18px}
.new{font-size:12px;font-weight:700;color:#0a6b2d;margin-left:6px}
details{font-size:14px;color:var(--ink-2)}summary{cursor:pointer;color:var(--muted)}
table{border-collapse:collapse;margin:8px 0}td{padding:2px 14px 2px 0;vertical-align:top}
td.n{text-align:right;font-variant-numeric:tabular-nums}
@media(max-width:600px){.w{padding:32px 18px 48px}.lead{grid-template-columns:40px 1fr}}
"""


def money(n):
    if not n:
        return "amount not stated"
    return f"${n / 1e6:.1f}M" if n >= 1e6 else f"${n:,}"


def link(url, text):
    if url and url.startswith("https://"):
        return f'<a href="{escape(url, quote=True)}">{escape(text)}</a>'
    return escape(text)


def _filing_line(e):
    f = e["filing"]
    place = ", ".join(x for x in (f["fields"]["city"]["value"], f["fields"]["state"]["value"]) if x)
    return (f'{escape(money(e["raised"]))} on a {link(f["view"], "Form D")} filed {escape(f["filed"])}'
            + (f" · {escape(place)}" if place else ""))


def _evidence(e):
    b = e["board"]
    rows = "".join(f"<li>{escape(line)}</li>" for line in b["evidence"] or [])
    return (f'<p>Board: {link(b["url"], b["ats"] + "/" + b["slug"])}, match scored {b["confidence"]} of 100.</p>'
            f"<ul>{rows}</ul>")


def _lead(e, today):
    fitting = [r for r in e["roles"] if r["tier"] in "AB"]
    roles = "".join(
        f'<li>{link(r["url"], r["title"])} <span class="muted">{escape(r["location"] or "location not stated")}'
        f' · tier {r["tier"]}</span>{"<span class=new>NEW</span>" if r["first_seen"] == today else ""}</li>'
        for r in fitting[:6])
    if len(fitting) > 6:
        roles += f'<li class="muted">and {len(fitting) - 6} more in feed.json</li>'
    parts = "".join(f'<tr><td>{escape(p["dimension"])}</td><td class=n>{p["points"]}</td><td>{escape(p["why"])}</td></tr>'
                    for p in e["parts"])
    return (f'<div class="lead"><div class="score">{e["score"]}</div><div><h3>{escape(e["company"])}</h3>'
            f'<div class="muted">{_filing_line(e)}</div><ul>{roles}</ul>'
            f"<details><summary>Why this score, and why I believe the match</summary><table>{parts}</table>"
            f"{_evidence(e)}</details></div></div>")


def _held(e):
    return (f'<div class="lead"><div class="score muted">?</div><div><h3>{escape(e["company"])}</h3>'
            f'<div class="muted">{_filing_line(e)}</div>'
            f"<details><summary>The evidence so far</summary>{_evidence(e)}</details></div></div>")


def page(feed, stats):
    today = stats["date"]
    leads = "".join(_lead(e, today) for e in feed["leads"]) or '<p class="muted">No leads today.</p>'
    held = "".join(_held(e) for e in feed["review"]) or '<p class="muted">Nothing is held.</p>'
    watching = "".join(f'<li>{escape(e["company"])} <span class="muted">{_filing_line(e)}</span></li>'
                       for e in feed["watching"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>signal feed: funded and hiring for go-to-market</title>
<style>{CSS}</style></head><body><div class="w">
<h1>signal feed</h1>
<p>Companies that recently told the SEC they raised a private round, and that have an open
go-to-market role on their public job board today. Rebuilt every day from public sources.
Nothing here is sent to anyone.</p>
<p class="muted">Updated {escape(today)}. Tracking {stats["accounts"]} funded companies:
{stats["leads"]} leads, {stats["held"]} held for a person, {stats["watching"]} with a job board but no fitting role yet.
The data is also in <a href="feed.json">feed.json</a>.</p>
<section><h2>Leads</h2>{leads}</section>
<section><h2>Held for a person</h2>
<p class="muted">A job board answered to a name like the filer's, but the evidence does not prove it is
the same company. These are not ranked until a person rules in <code>overrides.json</code>.</p>{held}</section>
<section><h2>Watching</h2>
<p class="muted">Matched companies with no tier A or B role open. They move up when one opens.</p>
<ul>{watching}</ul></section>
</div></body></html>
"""


def write(feed, stats):
    config.DOCS.mkdir(exist_ok=True)
    (config.DOCS / "feed.json").write_text(json.dumps({"run": stats, **feed}, indent=1, sort_keys=True) + "\n")
    (config.DOCS / "index.html").write_text(page(feed, stats))
