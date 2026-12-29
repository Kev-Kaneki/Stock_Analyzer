"""Tests for valuation.py. Run with: uv run pytest"""

from pytest import approx

from companies import load_companies
from valuation import company_value, compare, growth_needed


def test_company_value_with_no_growth():
    # 10 years of 100 at 10%, plus 2.5% growth forever after
    assert company_value(100, 0, 0.10) == approx(1141.37, abs=0.01)


def test_growth_needed_matches_price():
    assert growth_needed(2000, 100, 0.10) == approx(0.0771, abs=0.0001)


def test_growth_needed_is_none_without_cash_flow():
    assert growth_needed(2000, 0, 0.10) is None
    assert growth_needed(2000, -50, 0.10) is None


def test_compare_real_companies():
    companies = load_companies()
    assert compare(companies["NVDA"], 0.10)["needed"] == approx(0.095, abs=0.001)
    assert compare(companies["AAPL"], 0.10)["needed"] == approx(0.159, abs=0.001)
    assert compare(companies["KO"], 0.10)["needed"] == approx(0.133, abs=0.001)

    amazon = compare(companies["AMZN"], 0.10)
    assert amazon["needed"] is None
    assert amazon["gap"] is None
    assert len(amazon["warnings"]) == 1
