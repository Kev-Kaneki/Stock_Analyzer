"""Loads the saved company data from market.json."""

import json
from pathlib import Path

# market.json sits in the same folder as this file
DATA_FILE = Path(__file__).parent / "market.json"


def load_companies():
    """Return a dict of companies keyed by ticker symbol, like "NVDA"."""
    with open(DATA_FILE, encoding="utf-8") as f:
        data = json.load(f)
    return data["stocks"]


def load_risk_free():
    """The 10-year US Treasury yield as a decimal (5.04 in the file becomes 0.0504)."""
    with open(DATA_FILE, encoding="utf-8") as f:
        data = json.load(f)
    return data["index"]["^TNX"]["v"] / 100


if __name__ == "__main__":
    companies = load_companies()
    print(len(companies), "companies")
    print("Nvidia price:", companies["NVDA"]["price"])
