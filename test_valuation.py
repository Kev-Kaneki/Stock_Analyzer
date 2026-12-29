"""Tests for valuation.py. Run with: uv run pytest

Most tests use a made-up sample company with fixed numbers, so they keep passing when
market.json is refreshed with new prices.
"""

from pytest import approx

from companies import load_companies
from valuation import capm_discount, company_value, compare, growth_needed, sensitivity


def sample_company(fcf=100, ocf=150, growth=10):
    """A made-up company whose price tag is 2100 + 100 - 200 = 2000."""
    return {
        "symbol": "TEST",
        "name": "Test Company",
        "marketCap": 2100,
        "debt": 100,
        "cash": 200,
        "fcf": fcf,
        "ocf": ocf,
        "growth": growth,
    }


def test_company_value_with_no_growth():
    # 10 years of 100 at 10%, plus 2.5% growth forever after
    assert company_value(100, 0, 0.10) == approx(1141.37, abs=0.01)


def test_growth_needed_matches_price():
    assert growth_needed(2000, 100, 0.10) == approx(0.0771, abs=0.0001)


def test_growth_needed_is_none_without_cash_flow():
    assert growth_needed(2000, 0, 0.10) is None
    assert growth_needed(2000, -50, 0.10) is None


def test_compare_sample_company():
    result = compare(sample_company(), 0.10)
    assert result["price_tag"] == 2000
    assert result["needed"] == approx(0.0771, abs=0.0001)
    assert result["delivered"] == approx(0.10)
    assert result["gap"] == approx(0.10 - 0.0771, abs=0.0001)
    assert result["warnings"] == []


def test_compare_warnings():
    burning_cash = compare(sample_company(fcf=-50), 0.10)
    assert burning_cash["needed"] is None
    assert burning_cash["gap"] is None
    assert len(burning_cash["warnings"]) == 1

    # Free cash flow of 100 is under 40% of operating cash flow of 300
    heavy_spending = compare(sample_company(ocf=300), 0.10)
    assert len(heavy_spending["warnings"]) == 1


def test_sensitivity_table():
    table = sensitivity(sample_company())
    assert table["long_run"] == [0.02, 0.025, 0.03]
    assert len(table["rows"]) == 3
    # The middle cell uses our defaults (10% discount, 2.5% long run), so it matches growth_needed
    assert table["rows"][1]["needed"][1] == approx(0.0771, abs=0.0001)
    # A higher discount rate always needs more growth
    assert table["rows"][2]["needed"][1] > table["rows"][1]["needed"][1]


def test_capm_discount():
    # 4% risk free plus beta 1.0 times the 5% market premium
    assert capm_discount(1.0, 0.04) == approx(0.09)
    # A very low beta is kept at the 6% floor, a very high one at the 20% ceiling
    assert capm_discount(-0.5, 0.04) == 0.06
    assert capm_discount(4.0, 0.05) == 0.20


def test_every_real_company_works():
    # Whatever the latest prices are, every company gives an answer in range or None
    for company in load_companies().values():
        needed = compare(company, 0.10)["needed"]
        assert needed is None or -0.5 <= needed <= 1.0
