"""python3 test_feed.py. Standard library only, no network."""

import unittest
from datetime import date

import boards
import config
import edgar
import render
import resolve
import score

INDEX = """Description:           Daily Index of EDGAR Dissemination Feed by Form Type
Form Type   Company Name                                                  CIK         Date Filed  File Name
---------------------------------------------------------------------------------------------------------
D           Acme Robotics AI, Inc.                                        1999001     20261218    edgar/data/1999001/0001999001-26-000001.txt
D           Harbor Growth Fund II, L.P.                                   1999002     20261218    edgar/data/1999002/0001999002-26-000003.txt
D/A         Older Round Corp                                              1999003     20261218    edgar/data/1999003/0001999003-26-000002.txt
DEF 14A     Some Public Co                                                1999004     20261218    edgar/data/1999004/0001999004-26-000009.txt
"""

FORM_D = """<?xml version="1.0"?>
<edgarSubmission><submissionType>D</submissionType>
<primaryIssuer><cik>0001999001</cik><entityName>Acme Robotics AI, Inc.</entityName>
<issuerAddress><street1>1 Main St</street1><city>Austin</city><stateOrCountry>TX</stateOrCountry></issuerAddress>
<entityType>Corporation</entityType></primaryIssuer>
<offeringData><industryGroup><industryGroupType>Other Technology</industryGroupType></industryGroup>
<typeOfFiling><dateOfFirstSale><value>2026-12-05</value></dateOfFirstSale></typeOfFiling>
<offeringSalesAmounts><totalOfferingAmount>Indefinite</totalOfferingAmount><totalAmountSold>12000000</totalAmountSold></offeringSalesAmounts>
</offeringData></edgarSubmission>"""


def board(slug="acmeroboticsai", name=None, jobs=()):
    return {"ats": "greenhouse", "slug": slug, "name": name, "url": "https://x", "source": "https://x",
            "read_at": "t", "jobs": [boards._job(t, f"https://jobs/{i}", loc) for i, (t, loc) in enumerate(jobs)]}


def account(jobs, filed="2026-12-18", sold=12_000_000, confidence=95):
    fields = edgar.parse_form_d(FORM_D)
    fields["amount_sold"]["value"] = sold
    return {"cik": "1", "name": "Acme Robotics AI, Inc.",
            "filing": {"filed": filed, "accession": "a", "source": "https://s", "view": "https://v", "fields": fields},
            "board": {"status": "matched", "confidence": confidence, "ats": "greenhouse", "slug": "acme",
                      "name": None, "url": "https://b", "evidence": ["+50 x"]},
            "jobs": {f"https://jobs/{i}": {"title": t, "location": loc, "remote": bool(config.REMOTE.search(loc)),
                                           "first_seen": "2026-12-19"} for i, (t, loc) in enumerate(jobs)}}


class Edgar(unittest.TestCase):
    def test_index_keeps_new_form_d_only(self):
        rows = edgar.parse_index(INDEX)
        self.assertEqual([r["name"] for r in rows], ["Acme Robotics AI, Inc.", "Harbor Growth Fund II, L.P."])
        self.assertEqual(rows[0]["filed"], "2026-12-18")
        self.assertEqual(rows[0]["source"],
                         "https://www.sec.gov/Archives/edgar/data/1999001/000199900126000001/primary_doc.xml")

    def test_fund_names_are_skipped_before_fetching(self):
        self.assertTrue(edgar.looks_like_fund("Harbor Growth Fund II, L.P."))
        self.assertTrue(edgar.looks_like_fund("Elm Street Apartments LLC"))
        self.assertFalse(edgar.looks_like_fund("Acme Robotics AI, Inc."))

    def test_form_d_fields_keep_their_exact_text(self):
        f = edgar.parse_form_d(FORM_D)
        self.assertEqual(f["name"]["value"], "Acme Robotics AI, Inc.")
        self.assertEqual((f["city"]["value"], f["state"]["value"]), ("Austin", "TX"))
        self.assertEqual(f["amount_sold"], {"text": "12000000", "value": 12000000})
        self.assertEqual(f["amount_offered"], {"text": "Indefinite", "value": None})
        self.assertEqual(edgar.keep(f), (True, ""))

    def test_other_industries_are_dropped_with_a_reason(self):
        f = edgar.parse_form_d(FORM_D.replace("Other Technology", "Pooled Investment Fund"))
        kept, reason = edgar.keep(f)
        self.assertFalse(kept)
        self.assertIn("Pooled Investment Fund", reason)


    def test_small_rounds_are_dropped(self):
        f = edgar.parse_form_d(FORM_D.replace("12000000", "200000"))
        self.assertIn("under the floor", edgar.keep(f)[1])


class Resolve(unittest.TestCase):
    def test_names_normalize(self):
        self.assertEqual(resolve.tokens("The Acme Company, Inc."), ["acme"])
        self.assertEqual(resolve.normal("Acme Robotics AI, Inc. (dba Robo)"), "acmeroboticsai")

    def test_slug_candidates_strongest_first(self):
        self.assertEqual(resolve.slug_candidates("Acme Robotics AI, Inc."),
                         [("acmeroboticsai", "full"), ("acme-robotics-ai", "full"), ("acmerobotics", "stem")])
        self.assertEqual(resolve.slug_candidates("Vanta Inc."), [("vanta", "full")])

    def test_confirmed_name_and_city_is_a_match(self):
        b = board(name="Acme Robotics AI", jobs=[("Engineer", "Austin, TX")])
        points, evidence = resolve.confidence("Acme Robotics AI, Inc.", "Austin", "TX", "full", b)
        self.assertEqual(points, 100)
        self.assertEqual(resolve.status(points), "matched")
        self.assertEqual(len(evidence), 4)

    def test_short_stem_with_no_other_evidence_is_rejected(self):
        b = board(slug="bolt", jobs=[("Engineer", "Paris")])
        points, _ = resolve.confidence("Bolt AI, Inc.", "Austin", "TX", "stem", b)
        self.assertEqual(resolve.status(points), "rejected")

    def test_full_name_alone_is_held_for_a_person(self):
        b = board(slug="ramp", jobs=[("Engineer", "New York, NY")])
        points, _ = resolve.confidence("Ramp, Inc.", "Miami", "FL", "full", b)
        self.assertEqual(resolve.status(points), "review")

    def test_a_board_with_a_different_name_is_rejected(self):
        b = board(slug="acme", name="Acme Dental Group", jobs=[])
        points, _ = resolve.confidence("Acme AI, Inc.", "Austin", "TX", "stem", b)
        self.assertEqual(resolve.status(points), "rejected")


class Boards(unittest.TestCase):
    def test_three_services_parse_to_one_shape(self):
        g = boards.parse_greenhouse({"jobs": [{"title": "GTM Engineer", "absolute_url": "https://g/1",
                                               "location": {"name": "Remote - US"}}]})
        l = boards.parse_lever([{"text": "RevOps Lead", "hostedUrl": "https://l/1", "workplaceType": "remote",
                                 "categories": {"location": "Denver"}}])
        a = boards.parse_ashby({"jobs": [{"title": "AE", "jobUrl": "https://a/1", "location": "NYC", "isRemote": False},
                                         {"title": "Hidden", "jobUrl": "https://a/2", "isListed": False}]})
        self.assertEqual(g[0], {"title": "GTM Engineer", "url": "https://g/1", "location": "Remote - US", "remote": True})
        self.assertTrue(l[0]["remote"])
        self.assertEqual([j["title"] for j in a], ["AE"])


class Score(unittest.TestCase):
    today = date(2026, 12, 21)

    def test_role_tiers(self):
        for title, want in [("GTM Engineer", "A"), ("Senior Revenue Operations Manager", "A"),
                            ("Sales Engineer", "B"), ("Marketing Operations Lead", "B"),
                            ("Account Executive, Mid-Market", "C"), ("Staff Backend Engineer", None), ("GTM Recruiter", None),
                            ("Open Application- Business Operations", None)]:
            self.assertEqual(score.tier(title), want, title)

    def test_full_marks(self):
        total, parts, roles = score.score(account([("GTM Engineer", "Remote - US")], filed="2026-12-21",
                                                  sold=25_000_000, confidence=100), self.today)
        self.assertEqual(total, 100)
        self.assertEqual([p for _, p, _ in parts], [40, 25, 15, 10, 10])

    def test_recency_decays_to_zero(self):
        _, parts, _ = score.score(account([("GTM Engineer", "Remote")], filed="2026-09-01"), self.today)
        self.assertEqual(parts[1][1], 0)

    def test_feed_splits_leads_held_and_watching(self):
        lead = account([("Sales Engineer", "Austin, TX")])
        watch = dict(account([("Account Executive", "Austin, TX")]), cik="2")
        held = dict(account([("GTM Engineer", "Remote")]), cik="3")
        held["board"] = dict(held["board"], status="review", confidence=60)
        feed = score.build_feed({"accounts": {"1": lead, "2": watch, "3": held}}, self.today)
        self.assertEqual([len(feed[k]) for k in ("leads", "watching", "review")], [1, 1, 1])


class Render(unittest.TestCase):
    def test_outside_text_is_escaped_and_bad_links_are_not_links(self):
        a = account([("<script>alert(1)</script> GTM Engineer", "Remote")])
        a["name"] = "Evil <b>Co</b>"
        a["jobs"] = {"javascript:alert(1)": next(iter(a["jobs"].values()))}
        feed = score.build_feed({"accounts": {"1": a}}, date(2026, 12, 21))
        html = render.page(feed, {"date": "2026-12-21", "accounts": 1, "leads": 1, "held": 0, "watching": 0})
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<b>Co</b>", html)
        self.assertNotIn('href="javascript', html)


if __name__ == "__main__":
    unittest.main()
