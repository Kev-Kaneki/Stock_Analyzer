"""Web server: serves the page, and sends the comparison for every company as JSON.

Run with: uv run uvicorn server:app --reload
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from companies import load_companies
from explain import explain
from valuation import compare, sensitivity

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Stock Analyzer")
# Files in the static folder (page, styles, script) are sent to the browser as they are
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Read market.json once when the server starts, not on every request
COMPANIES = load_companies()


@app.get("/")
def home():
    """The page itself."""
    return FileResponse(STATIC / "index.html")


@app.get("/api/companies")
def companies(discount: float = Query(0.10, ge=0.06, le=0.20)):
    """Growth needed against growth delivered, for every company, at one discount rate."""
    return [compare(company, discount) for company in COMPANIES.values()]


@app.get("/api/company/{symbol}")
def company_detail(symbol: str):
    """One company's price history and its sensitivity table."""
    if symbol not in COMPANIES:
        raise HTTPException(status_code=404, detail="Unknown company")
    company = COMPANIES[symbol]
    prices = company["hist"]["v"]
    return {
        "year_change": prices[-1] / prices[0] - 1,
        "symbol": symbol,
        "name": company["name"],
        "industry": company["industry"],
        "price": company["price"],
        "as_of": company["asOf"],
        "history": company["hist"],
        "sensitivity": sensitivity(company),
    }


@app.get("/api/explain/{symbol}")
def explain_company(symbol: str, discount: float = Query(0.10, ge=0.06, le=0.20)):
    """A plain words explanation of one company, checked so it only uses Python's numbers."""
    if symbol not in COMPANIES:
        raise HTTPException(status_code=404, detail="Unknown company")
    return explain(compare(COMPANIES[symbol], discount), discount)
