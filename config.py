"""Everything tunable lives here. The scoring numbers are mirrored in prose in rubric.md.
If you change one, change both."""

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEDGER_FILE = ROOT / "state" / "ledger.json"
RUNS_FILE = ROOT / "state" / "runs.jsonl"
OVERRIDES_FILE = ROOT / "overrides.json"
DOCS = ROOT / "docs"

CLIENT = "signal-feed/0.1"
BOARD_USER_AGENT = CLIENT + " (reads public job boards)"
# The SEC refuses automated requests that do not declare who is asking. The contact is never
# written in this repository. It comes from the environment, and the run stops without it.
SEC_CONTACT = os.environ.get("SEC_CONTACT", "").strip()

SEC_INTERVAL = 0.2      # seconds between SEC requests; the SEC's published limit is 10 a second
BOARD_INTERVAL = 0.4
MAX_FILINGS_PER_RUN = 600

DEFAULT_DAYS = 3                # how far back a normal run looks for index files it has not read
MAX_FILING_AGE_DAYS = 120       # a funding signal older than this is dropped
REPROBE_AFTER_DAYS = 7          # how often to look again for a job board that was not found

# Names that are plainly investment vehicles are skipped before any filing is fetched.
FUND_NAME = re.compile(
    r"\b(funds?|l\.?p\.?|trust|reit|spv|feeder|offshore|a series of|real estate|realty|"
    r"propert(?:y|ies)|apartments|fund [ivx]+)\b",
    re.I,
)

# Form D item 4, "Industry Group". Only operating companies in these groups are kept.
INDUSTRIES_KEPT = {
    "Computers",
    "Other Technology",
    "Telecommunications",
    "Business Services",
    "Other Health Care",
    "Other",
}

# A round smaller than this is left out. Most of them are not companies that are hiring.
MIN_RAISED = 500_000

# Entity resolution. See resolve.py for how the points are earned.
MATCH_AT = 70       # at or above: the board is treated as the issuer's
REVIEW_AT = 40      # between REVIEW_AT and MATCH_AT: held for a person

# Rubric for the job-lead view. 100 points.
ROLE_POINTS = {"A": 40, "B": 25, "C": 10}
ROLE_PATTERNS = {
    "A": [
        r"\bgtm\b",
        r"go[- ]to[- ]market",
        r"revenue operations",
        r"\brev\s?ops\b",
        r"\b(marketing|revenue|growth) engineer",
        r"\b(sales|marketing|revenue|business) systems",
        r"\b(sales|marketing|revenue) automation",
    ],
    "B": [
        r"\b(sales|marketing|growth|business|customer) operations",
        r"\b(sales|solutions?|forward[- ]deployed) (engineer|architect)",
        r"\bcrm\b",
        r"\bautomation engineer",
        r"\bai (engineer|agent|automation|solutions)",
    ],
    "C": [
        r"account executive",
        r"\bsales\b",
        r"\bmarketing\b",
        r"customer success",
        r"business development",
        r"\b[sb]dr\b",
        r"\bpartnerships\b",
        r"\bgrowth\b",
    ],
}
# A recruiter for the go-to-market team is not a go-to-market role.
ROLE_EXCLUDE = re.compile(r"recruit|\bhrbp\b|talent|people partner|open application|general application|\bintern\b", re.I)
RECENCY_POINTS = 25
RECENCY_WINDOW_DAYS = 90
SIZE_BANDS = [(20_000_000, 15), (5_000_000, 12), (1_000_000, 8), (1, 4)]
LOCATION_POINTS = 10
REMOTE = re.compile(r"\bremote\b", re.I)
HOME = re.compile(r"cincinnati|\bohio\b|,\s*oh\b", re.I)
CONFIDENCE_POINTS = 10
