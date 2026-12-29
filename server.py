"""Web server: sends the comparison for every company to the page as JSON.

Run with: uv run uvicorn server:app --reload
"""

from fastapi import FastAPI, Query

from companies import load_companies
from valuation import compare

app = FastAPI(title="Stock Analyzer")

# Read market.json once when the server starts, not on every request
COMPANIES = load_companies()


@app.get("/api/companies")
def companies(discount: float = Query(0.10, ge=0.06, le=0.20)):
    """Growth needed against growth delivered, for every company, at one discount rate."""
    return [compare(company, discount) for company in COMPANIES.values()]
