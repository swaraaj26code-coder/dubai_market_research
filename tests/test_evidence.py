"""How evidence becomes a status. Case numbers refer to docs/10-evaluation-plan.md."""

import json
import re
from datetime import date, timedelta

import pytest

from dvi import stored
from dvi.check import (
    ALWAYS_CRITICAL,
    PAID,
    comparable_price,
    independent,
    number_problem,
    numbers,
    overview,
    quote_problem,
    status,
    summary,
)
from dvi.gates import Evidence
from dvi.scoring import demand_points

TODAY = date(2026, 12, 25)
S = stored.Source
SOURCES = {
    "GOV": S("GOV", "Ministry", "https://gov.example", True, "A", "APPROVE", ""),
    "LAW": S("LAW", "Law portal", "https://law.example", True, "A", "APPROVE", ""),
    "SHOP": S("SHOP", "Shop", "https://shop.example", True, "B", "APPROVE", ""),
    "NEWS": S("NEWS", "News One", "https://one.example", False, "C", "APPROVE", ""),
    "BLOG": S("BLOG", "Blog Two", "https://two.example", False, "C", "APPROVE", ""),
}


def claim(**changes):
    return {
        "id": "C-1", "text": "A fact", "value": None, "unit": "NONE", "geography": "UAE", "period": None, "method": "m",
        "kind": "OTHER", "criticality": "MATERIAL", "signal": None, "vat": "UNSTATED", "promotional": False,
        "reviewed_by": None, "supported": None,
    } | changes  # fmt: skip


def proof(source, stance="SUPPORTS", **changes):
    return {
        "source_id": source, "url": "https://x.example", "excerpt": f"words from {source}", "stance": stance,
        "geography": "UAE", "original": None, "method": "m", "fetched_on": "2026-12-25", "published_on": None,
        "found_by": "first search", "reason": "",
    } | changes  # fmt: skip


def result(c, *evidence, today=TODAY):
    return status(c, list(evidence), SOURCES, today)[0]


def test_cs01_official_source_beats_a_blog():
    assert result(claim(), proof("GOV"), proof("BLOG", "CONTRADICTS")) == "VERIFIED"
    assert result(claim(), proof("NEWS"), proof("BLOG", "CONTRADICTS")) == "CONTRADICTED"


def test_cs02_national_figure_is_not_a_dubai_figure():
    assert result(claim(geography="DUBAI"), proof("GOV")) == "PARTIALLY_VERIFIED"


def test_cs03_official_sources_that_disagree():
    assert result(claim(), proof("GOV"), proof("LAW", "CONTRADICTS")) == "CONTRADICTED"


def test_cs04_copies_of_one_release_count_once():
    copies = [
        proof("NEWS", original="Press release 7"),
        proof("BLOG", original="press release 7", excerpt="other text"),
    ]
    assert independent(copies, SOURCES, False) == 1
    assert result(claim(), *copies) == "PARTIALLY_VERIFIED"
    assert result(claim(), proof("NEWS", excerpt="first wording here"), proof("BLOG", excerpt="42 other")) == "VERIFIED"


def test_cs05_secondary_sources_alone_never_settle_a_legal_claim():
    law = claim(kind="LAW", criticality="CRITICAL", reviewed_by="Ana", supported=True)
    assert result(law, proof("NEWS")) == "PARTIALLY_VERIFIED"
    assert result(law, proof("NEWS"), proof("BLOG", "CONTRADICTS")) == "CONTRADICTED"


def test_independence_in_doubt_means_one_source():
    same_words = [proof("NEWS", excerpt="Sales grew fast in Dubai"), proof("BLOG", excerpt="Sales grew fast in Dubai!")]
    citing = [proof("NEWS", original="Blog Two"), proof("BLOG", original="News One", excerpt="zzz")]  # FS-05
    no_method = [proof("NEWS", method=None, excerpt="abc"), proof("BLOG", method=None, excerpt="xyz")]
    assert independent(same_words, SOURCES, False) == independent(citing, SOURCES, False) == 1
    assert independent(no_method, SOURCES, True) == 1
    assert independent(no_method, SOURCES, False) == 2


@pytest.mark.parametrize("signal, cap", [("COMPLAINT", 25), ("SEARCH_INTEREST", 35), ("STATED_INTENT", 50),
                                         ("MARKET_TRANSACTION", 75)])  # fmt: skip
def test_fd01_to_fd04_demand_is_capped_by_the_kind_of_signal(signal, cap):
    claims = overview([claim(signal=signal, evidence=[proof("GOV")])], SOURCES, {}, TODAY)
    found = summary(claims)
    assert found == Evidence((), (signal,), material_statuses=("VERIFIED",))
    assert demand_points(100, found.verified_signals) == cap


def test_fs02_fs04_invented_figures_and_altered_quotes_are_caught():
    page = "The market grew to AED 3.2 million in 2025."
    assert quote_problem("grew to AED 3.2 million", page) is None
    assert quote_problem("grew to AED 3.3 million", page)
    assert quote_problem("  ", page)
    assert number_problem("The market is worth AED 3,200,000", None, page) is None
    assert "4" in number_problem("The market grew 4%", None, page)
    assert number_problem("The market grew", "9", page)
    assert numbers("1.5bn and 20k") == {1_500_000_000, 20_000}


def test_fs03_market_size_needs_a_method_and_a_date():
    old, new = "2024-01-01", "2026-06-01"
    assert result(claim(kind="MARKET", method=None), proof("GOV", published_on=new)) == "PARTIALLY_VERIFIED"
    assert result(claim(kind="MARKET"), proof("GOV")) == "PARTIALLY_VERIFIED"
    assert result(claim(kind="MARKET"), proof("GOV", published_on=new)) == "VERIFIED"
    assert result(claim(kind="MARKET"), proof("GOV", published_on=old)) == "OUTDATED"


def test_cp01_cp03_cp04_prices():
    seen = (TODAY - timedelta(days=45)).isoformat()
    assert result(claim(kind="PRICE"), proof("SHOP", fetched_on=seen)) == "OUTDATED"
    assert result(claim(kind="PRICE"), proof("SHOP")) == "VERIFIED"
    price = claim(kind="PRICE", value="105", unit="AED", vat="INCLUDED")
    assert comparable_price(price) == comparable_price(price | {"value": "100", "vat": "EXCLUDED"}) == "100.00"
    assert comparable_price(price | {"value": "100", "unit": "USD", "vat": "EXCLUDED"}) == "367.25"
    assert comparable_price(price | {"vat": "UNSTATED"}) is None


def test_critical_claims_need_an_official_source_and_a_person():
    c = claim(criticality="CRITICAL")
    assert result(c, proof("GOV")) == "PARTIALLY_VERIFIED"
    assert result(c | {"reviewed_by": "Ana", "supported": True}, proof("GOV")) == "VERIFIED"
    assert result(c | {"reviewed_by": "Ana", "supported": False}, proof("GOV")) == "UNVERIFIED"
    assert result(c | {"reviewed_by": "Ana", "supported": True}, proof("SHOP")) == "PARTIALLY_VERIFIED"


def test_rs03_withdrawn_source_and_missing_evidence():
    assert (
        result(claim(), proof("GONE")) == result(claim()) == result(claim(), proof("GOV", stance=None)) == "UNVERIFIED"
    )


# The stored research itself


def test_stored_claims_are_complete_and_follow_the_rules():
    claims, usable, keys = stored.claims(), stored.usable_sources(), set(stored.scenarios())
    assert len({c["id"] for c in claims}) == len(claims) >= 20
    elsewhere = set(re.findall(r"C-\d{2,}", json.dumps([stored.opportunities(), stored.findings()])))
    for c in claims:
        assert c["evidence"] and set(c["scenarios"]) <= keys and (c["scenarios"] or c["id"] in elsewhere), c["id"]
        if (c["kind"] in ALWAYS_CRITICAL or c["signal"] in PAID) and c["criticality"] != "CRITICAL":
            assert all(e["stance"] == "REPLACED" for e in c["evidence"]), c["id"]
        for e in c["evidence"]:
            assert usable[e["source_id"]].owns(e["url"]) and e["url"].startswith("https://"), c["id"]
            assert 0 < len(e["excerpt"]) <= 300 and len(e["sha256"]) == 64
            if e["stance"] == "SUPPORTS":
                assert number_problem(c["text"], c["value"], e["excerpt"]) is None, c["id"]
    text = json.dumps(claims)
    assert "wafeq" not in text.lower()  # its terms forbid automated reading


def test_rg_a_known_wrong_rules_are_shown_as_outdated():
    by_text = {c["text"]: c["status"] for c in overview(stored.claims(), stored.usable_sources(), {}, TODAY)}
    assert by_text["Small Business Relief ends on 31 December 2026."] == "OUTDATED"
    assert by_text["Cabinet Decision 106 of 2025 sets the e-invoicing fines."] == "OUTDATED"
    assert "CONTRADICTED" not in by_text.values()
