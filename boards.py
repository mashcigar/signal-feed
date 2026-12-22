"""Signal 2, intent. Reads a company's public job board on Greenhouse, Lever or Ashby.

Each reader returns (state, board). State is "found", "absent" (the service says no such
board) or "error" (the service did not answer). A caller must never treat "error" as "absent":
an outage should not close every role on the page."""

import json
from datetime import datetime, timezone

import config
import fetch

ATS = ("greenhouse", "lever", "ashby")


def _get(url):
    status, text = fetch.get(url, config.BOARD_USER_AGENT, config.BOARD_INTERVAL)
    if status == 404:
        return "absent", None
    if status != 200:
        return "error", None
    try:
        return "found", json.loads(text)
    except json.JSONDecodeError:
        return "error", None


def _job(title, url, location, remote=False):
    location = (location or "").strip()
    return {"title": (title or "").strip(), "url": url, "location": location,
            "remote": bool(remote) or bool(config.REMOTE.search(location))}


def parse_greenhouse(data):
    return [_job(j.get("title"), j.get("absolute_url"), (j.get("location") or {}).get("name"))
            for j in data.get("jobs", []) if j.get("absolute_url")]


def parse_lever(data):
    return [_job(j.get("text"), j.get("hostedUrl"), (j.get("categories") or {}).get("location"),
                 j.get("workplaceType") == "remote")
            for j in data if isinstance(j, dict) and j.get("hostedUrl")]


def parse_ashby(data):
    return [_job(j.get("title"), j.get("jobUrl"), j.get("location"), j.get("isRemote"))
            for j in data.get("jobs", []) if j.get("jobUrl") and j.get("isListed", True)]


def read(ats, slug):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    name = None
    if ats == "greenhouse":
        source = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
        state, data = _get(source)
        if state != "found":
            return state, None
        jobs = parse_greenhouse(data)
        _, about = _get(f"https://boards-api.greenhouse.io/v1/boards/{slug}")
        name = (about or {}).get("name")
        page = f"https://boards.greenhouse.io/{slug}"
    elif ats == "lever":
        source = f"https://api.lever.co/v0/postings/{slug}?mode=json"
        state, data = _get(source)
        if state != "found":
            return state, None
        jobs = parse_lever(data)
        if not jobs:
            return "absent", None   # Lever answers an unknown name with an empty list
        page = f"https://jobs.lever.co/{slug}"
    elif ats == "ashby":
        source = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
        state, data = _get(source)
        if state != "found":
            return state, None
        jobs = parse_ashby(data)
        page = f"https://jobs.ashbyhq.com/{slug}"
    else:
        raise ValueError(ats)
    return "found", {"ats": ats, "slug": slug, "name": name, "jobs": jobs,
                     "source": source, "url": page, "read_at": now}
