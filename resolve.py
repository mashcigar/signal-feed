"""Entity resolution: is this job board the same company as this SEC filer?

The two sources share no identifier. The SEC knows a company by its legal name and a number.
A job board knows it by a short name the company chose. This module guesses the short names,
then scores each board that answers on the evidence, and says what the evidence was. A match
that is plausible but not proven is held for a person, never ranked."""

import re

import config

LEGAL = {"inc", "incorporated", "corp", "corporation", "llc", "ltd", "limited", "co", "company",
         "pbc", "plc", "the", "holdings", "group"}
DESCRIPTORS = {"ai", "labs", "lab", "technologies", "technology", "tech", "health", "systems",
               "software", "bio", "robotics", "security", "data", "analytics", "solutions",
               "networks", "studio", "studios", "hq", "app", "io"}


def tokens(name):
    name = re.sub(r"\(.*?\)|d/b/a.*$|\bdba\b.*$", " ", name.lower())
    words = re.sub(r"[^a-z0-9]+", " ", name.replace("&", " and ")).split()
    while words and words[-1] in LEGAL:
        words.pop()
    if words and words[0] == "the":
        words = words[1:]
    return words


def normal(name):
    return "".join(tokens(name or ""))


def slug_candidates(name):
    """(slug, how) pairs, strongest first. "full" uses the whole name, "stem" drops a trailing
    descriptor such as "AI" or "Labs", which is a weaker guess."""
    words = tokens(name)
    if not words:
        return []
    out = [("".join(words), "full")]
    if len(words) > 1:
        out.append(("-".join(words), "full"))
        if words[-1] in DESCRIPTORS:
            out.append(("".join(words[:-1]), "stem"))
    seen, unique = set(), []
    for slug, how in out:
        if slug not in seen and len(slug) >= 3:
            seen.add(slug)
            unique.append((slug, how))
    return unique


def confidence(issuer_name, city, state, how, board):
    """Returns (points 0 to 100, evidence lines)."""
    points, evidence = 0, []
    full = normal(issuer_name)

    if how == "full":
        points += 50
        evidence.append(f"+50 board name {board['slug']!r} is the whole issuer name")
    else:
        points += 25
        evidence.append(f"+25 board name {board['slug']!r} is the issuer name minus its last word")

    if board.get("name"):
        theirs = normal(board["name"])
        if theirs == full:
            points += 35
            evidence.append(f"+35 the board calls itself {board['name']!r}, the same name")
        elif theirs and (full.startswith(theirs) or theirs.startswith(full)):
            points += 20
            evidence.append(f"+20 the board calls itself {board['name']!r}, a partial match")
        else:
            points -= 40
            evidence.append(f"-40 the board calls itself {board['name']!r}, a different name")

    places = " | ".join(j["location"] for j in board["jobs"]).lower()
    if city and city.lower() in places:
        points += 20
        evidence.append(f"+20 a role is located in {city}, the city on the filing")
    elif state and re.search(rf",\s*{re.escape(state.lower())}\b", places):
        points += 10
        evidence.append(f"+10 a role is located in {state}, the state on the filing")

    if len(full) >= 8:
        points += 10
        evidence.append("+10 the name is long enough to be distinctive")
    elif len(board["slug"]) <= 4:
        points -= 10
        evidence.append("-10 the name is four characters or fewer, so collisions are likely")

    return max(0, min(100, points)), evidence


def status(points):
    if points >= config.MATCH_AT:
        return "matched"
    return "review" if points >= config.REVIEW_AT else "rejected"
