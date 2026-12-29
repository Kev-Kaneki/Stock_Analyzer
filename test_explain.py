"""Tests for explain.py, using fake models so no real model is needed. Run with: uv run pytest"""

import httpx

from companies import load_companies
from explain import explain, facts_for, made_up_numbers
from valuation import compare

NVIDIA = compare(load_companies()["NVDA"], 0.10)
FACTS = facts_for(NVIDIA, 0.10)


def test_made_up_numbers_allows_facts():
    text = "At a 10.0% discount rate the price needs 9.5% growth a year for 10 years."
    assert made_up_numbers(text, FACTS) == []


def test_made_up_numbers_catches_invented():
    text = "The price needs 9.5% growth, and the stock could double by 2030."
    assert made_up_numbers(text, FACTS) == [2030]


def test_honest_model_is_used():
    def fake_model(messages):
        return "Nvidia needs 9.5% growth a year but grew 93.3% last year."

    assert explain(NVIDIA, 0.10, ask=fake_model)["source"] == "model"


def test_model_gets_one_retry():
    answers = ["It will grow 50% next year.", "It needs 9.5% a year."]

    def fake_model(messages):
        return answers.pop(0)

    result = explain(NVIDIA, 0.10, ask=fake_model)
    assert result == {"text": "It needs 9.5% a year.", "source": "model"}


def test_lying_model_falls_back_to_template():
    def fake_model(messages):
        return "It will grow 50% next year."

    result = explain(NVIDIA, 0.10, ask=fake_model)
    assert result["source"] == "template"
    assert made_up_numbers(result["text"], FACTS) == []


def test_missing_model_falls_back_to_template():
    def fake_model(messages):
        raise httpx.ConnectError("no server")

    assert explain(NVIDIA, 0.10, ask=fake_model)["source"] == "template"
