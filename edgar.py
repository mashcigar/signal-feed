"""Signal 1, money. Reads the SEC's daily index of filings and the Form D documents it lists.

A Form D is the notice a company files with the SEC after it sells securities in a private
round. It is public, structured and free."""

import re
import xml.etree.ElementTree as ET

import config
import fetch

ARCHIVES = "https://www.sec.gov/Archives/"
ROW = re.compile(r"^(D)\s{2,}(.+?)\s{2,}(\d{1,10})\s+(\d{8})\s+(edgar/data/\S+)\s*$")


def user_agent():
    if not config.SEC_CONTACT:
        raise SystemExit(
            "SEC_CONTACT is not set. The SEC requires automated readers to declare a contact\n"
            "email. Set it in the environment (export SEC_CONTACT=you@example.com) and run again.\n"
            "To rebuild the page from the stored ledger without the network: python3 feed.py --offline"
        )
    return f"{config.CLIENT} {config.SEC_CONTACT}"


def index_url(day):
    quarter = (day.month - 1) // 3 + 1
    return f"{ARCHIVES}edgar/daily-index/{day.year}/QTR{quarter}/form.{day:%Y%m%d}.idx"


def parse_index(text):
    """New Form D notices only. Amendments (D/A) restate an older round and are left out."""
    rows = []
    for line in text.splitlines():
        m = ROW.match(line)
        if not m:
            continue
        _, name, cik, filed, path = m.groups()
        accession = path.rsplit("/", 1)[-1].removesuffix(".txt")
        folder = f"{ARCHIVES}edgar/data/{int(cik)}/{accession.replace('-', '')}/"
        rows.append({
            "name": name.strip(),
            "cik": str(int(cik)),
            "filed": f"{filed[:4]}-{filed[4:6]}-{filed[6:]}",
            "accession": accession,
            "source": folder + "primary_doc.xml",
            "view": folder + "xslFormDX01/primary_doc.xml",
        })
    return rows


def looks_like_fund(name):
    return bool(config.FUND_NAME.search(name))


def _amount(text):
    return int(text) if text and text.isdigit() else None


def parse_form_d(xml_text):
    """Each field keeps the exact text it was read from, next to the value derived from it."""
    root = ET.fromstring(xml_text)

    def text(*path):
        node = root
        for tag in path:
            node = next((c for c in node.iter() if c.tag.rsplit("}", 1)[-1] == tag), None)
            if node is None:
                return None
        return (node.text or "").strip() or None

    sold = text("offeringSalesAmounts", "totalAmountSold")
    offered = text("offeringSalesAmounts", "totalOfferingAmount")
    fields = {
        "name": {"text": text("primaryIssuer", "entityName")},
        "city": {"text": text("primaryIssuer", "issuerAddress", "city")},
        "state": {"text": text("primaryIssuer", "issuerAddress", "stateOrCountry")},
        "entity_type": {"text": text("primaryIssuer", "entityType")},
        "industry": {"text": text("offeringData", "industryGroupType")},
        "first_sale": {"text": text("offeringData", "dateOfFirstSale", "value")},
        "amount_sold": {"text": sold, "value": _amount(sold)},
        "amount_offered": {"text": offered, "value": _amount(offered)},
    }
    for f in fields.values():
        f.setdefault("value", f["text"])
    return fields


def keep(fields):
    """Returns (kept, reason)."""
    industry = fields["industry"]["value"]
    if industry not in config.INDUSTRIES_KEPT:
        return False, f"industry group is {industry!r}"
    if not fields["name"]["value"]:
        return False, "no issuer name"
    raised = fields["amount_sold"]["value"] or fields["amount_offered"]["value"] or 0
    if raised < config.MIN_RAISED:
        return False, f"raised ${raised:,}, under the floor"
    return True, ""


def read_index(day):
    status, text = fetch.get(index_url(day), user_agent(), config.SEC_INTERVAL)
    return status, parse_index(text) if status == 200 else []


def read_filing(row):
    status, text = fetch.get(row["source"], user_agent(), config.SEC_INTERVAL)
    if status != 200:
        return None
    try:
        return parse_form_d(text)
    except ET.ParseError:
        return None
