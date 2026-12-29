"""Web server: serves the page, and sends the comparison for every company as JSON.

Run with: uv run uvicorn server:app --reload
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from companies import load_companies, load_risk_free
from compare import MAX_COMPANIES, compare_picks, load_events
from explain import explain
from valuation import MARKET_PREMIUM, capm_discount, compare, sensitivity

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Stock Analyzer")
# Files in the static folder (page, styles, script) are sent to the browser as they are
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Read market.json once when the server starts, not on every request
COMPANIES = load_companies()
EVENTS = load_events()
RISK_FREE = load_risk_free()
SAVED_COMPARISONS = {}


def discount_for(company, discount, capm):
    """The slider's rate for every company, or with capm=true each company's own CAPM rate."""
    if capm:
        return capm_discount(company["beta"], RISK_FREE)
    return discount


@app.get("/")
def home():
    """The page itself."""
    return FileResponse(STATIC / "index.html")


@app.get("/api/companies")
def companies(discount: float = Query(0.10, ge=0.06, le=0.20), capm: bool = False):
    """Growth needed against growth delivered, for every company."""
    return [compare(c, discount_for(c, discount, capm)) for c in COMPANIES.values()]


@app.get("/api/capm")
def capm_inputs():
    """The inputs behind the CAPM rates, so the page can show them."""
    return {"risk_free": RISK_FREE, "market_premium": MARKET_PREMIUM}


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


@app.get("/api/compare")
def compare_companies(
    symbols: str, discount: float = Query(0.10, ge=0.06, le=0.20), capm: bool = False
):
    """Compare up to 4 companies, given like ?symbols=NVDA,AMD, with a source for every fact."""
    picked = [symbol for symbol in symbols.split(",") if symbol]
    if not 1 <= len(picked) <= MAX_COMPANIES:
        raise HTTPException(status_code=400, detail=f"Pick between 1 and {MAX_COMPANIES} companies")
    if any(symbol not in COMPANIES for symbol in picked):
        raise HTTPException(status_code=404, detail="Unknown company")

    # The data does not change while the server runs, so the same picks give the same facts.
    # Keep checked model answers and reuse them: a second click is instant.
    key = (tuple(sorted(picked)), discount, capm)
    if key not in SAVED_COMPARISONS:
        discounts = {s: discount_for(COMPANIES[s], discount, capm) for s in picked}
        result = compare_picks(COMPANIES, picked, discounts, EVENTS)
        if result["source"] != "model":
            return result  # do not keep the fallback, so the model is tried again next time
        SAVED_COMPARISONS[key] = result
    return SAVED_COMPARISONS[key]


@app.get("/api/explain/{symbol}")
def explain_company(
    symbol: str, discount: float = Query(0.10, ge=0.06, le=0.20), capm: bool = False
):
    """A plain words explanation of one company, checked so it only uses Python's numbers."""
    if symbol not in COMPANIES:
        raise HTTPException(status_code=404, detail="Unknown company")
    rate = discount_for(COMPANIES[symbol], discount, capm)
    return explain(compare(COMPANIES[symbol], rate), rate)
