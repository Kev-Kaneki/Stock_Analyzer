"""Tests for compare.py, using made-up companies and fake models. Run with: uv run pytest"""

from compare import biggest_moves, build_sources, check, compare_picks


def sample_company(name, cik):
    """A made-up company: price tag 2000, cash flow 100, grew 10%, so it needs 7.7% at 10%."""
    return {
        "symbol": name[:4].upper(),
        "name": name,
        "cik": cik,
        "marketCap": 2100,
        "debt": 100,
        "cash": 200,
        "fcf": 100,
        "ocf": 150,
        "growth": 10,
        "price": 60.0,
        "asOf": "2026-12-28",
        "hist": {"d": ["2026-01-02", "2026-01-07", "2026-01-12"], "v": [50.0, 55.0, 60.0]},
    }


COMPANIES = {"TEST": sample_company("Test Company", 1), "OTHR": sample_company("Other Company", 2)}
EVENTS = {
    "TEST": [
        {
            "date": "2026-11-17",
            "items": ["reported quarterly or annual results"],
            "url": "https://www.sec.gov/example",
        }
    ]
}
RATES = {"TEST": 0.10, "OTHR": 0.10}
SOURCES = build_sources(COMPANIES, ["TEST", "OTHR"], RATES, EVENTS)


def test_biggest_moves():
    rise, fall = biggest_moves({"d": ["a", "b", "c"], "v": [100, 110, 99]})
    assert rise[1:] == ("a", "b")
    assert fall[1:] == ("b", "c")


def test_every_fact_has_a_source():
    assert len(SOURCES) > 0
    for source in SOURCES:
        assert source["id"].startswith("S")
        assert source["url"].startswith("https://")
    assert any("8-K" in source["text"] for source in SOURCES)


def test_check_passes_a_good_answer():
    assert check("Test Company needs 7.7% growth a year [S1].", SOURCES) == []


def test_check_catches_problems():
    assert check("Test Company needs 7.7% growth a year [S99].", SOURCES)  # unknown tag
    assert check("Test Company needs 7.7% growth a year.", SOURCES)  # no tag
    assert check("Test Company will double by 2030 [S1].", SOURCES)  # invented number


def test_check_catches_wrong_citation():
    # S1 is Test Company's growth needed; its price history fact holds the 20.0% change
    price_fact = next(s for s in SOURCES if "share price changed" in s["text"])
    assert check(f"The price changed 20.0% [{price_fact['id']}].", SOURCES) == []
    assert check("The price changed 20.0% [S1].", SOURCES)  # real number, wrong source


def test_lying_model_falls_back_to_template():
    def fake_model(messages):
        return "Test Company will grow 50% next year [S1]."

    result = compare_picks(COMPANIES, ["TEST", "OTHR"], RATES, EVENTS, ask=fake_model)
    assert result["source"] == "template"
    assert check(result["text"], SOURCES) == []
    assert len(result["sources"]) == len(SOURCES)


def test_honest_model_is_used():
    def fake_model(messages):
        return "Test Company needs 7.7% a year [S1].\nOther Company is the same [S1]."

    result = compare_picks(COMPANIES, ["TEST", "OTHR"], RATES, EVENTS, ask=fake_model)
    assert result["source"] == "model"
