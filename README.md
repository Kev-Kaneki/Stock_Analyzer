# Stock Analyzer

A stock price is a bet on future growth. This app works backwards from a company's price to the
yearly growth in free cash flow that the price needs (a reverse discounted cash flow), and
compares it with the revenue growth the company delivered last year.

## How it works

1. **Price tag.** Market value plus debt minus cash (enterprise value).
2. **Value from growth.** `company_value` discounts 10 years of growing free cash flow to today,
   then adds a terminal value that assumes 2.5% growth forever after year 10.
3. **Growth needed.** `growth_needed` searches between -50% and 100% a year by bisection: guess
   the middle, keep the half that contains the answer, repeat. It returns no answer if free cash
   flow is zero or negative, or if no growth in that range fits the price.
4. **Compare.** Gap = growth delivered minus growth needed. A positive gap means the company grew
   faster last year than its price requires.
5. **Explain.** A language model writes a short explanation using only facts from Python. Any
   number in its answer that is not in those facts is caught; the model gets one retry, then the
   page shows a plain template instead.

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run uvicorn server:app --reload
```

Open http://127.0.0.1:8000 and move the discount slider (6% to 20%).

For explanations, run any OpenAI compatible server, such as LM Studio's local server. Copy
`.env.example` to `.env` to change the address, model or key.

Other commands:

```
uv run pytest                  # tests
uv run ruff check .            # lint
uv run python fetch_data.py    # refresh market.json from Yahoo Finance and SEC EDGAR
```

## Files

| File | What it does |
|---|---|
| `fetch_data.py` | Downloads prices and SEC filings and writes `market.json` |
| `market.json` | Saved company data, so the app works offline |
| `companies.py` | Loads the companies from `market.json` |
| `valuation.py` | All finance math: `company_value`, `growth_needed`, `compare` |
| `explain.py` | Model explanations and the invented number check |
| `server.py` | FastAPI server: the page, `/api/companies` and `/api/explain/{symbol}` |
| `static/` | The page: HTML, CSS, and JavaScript that draws the table and SVG chart |
| `test_*.py` | pytest tests, using fixed sample companies and a fake model |

## Limits

- **Apples and oranges.** Growth needed is for free cash flow; growth delivered is revenue.
  They often move together, but not always.
- **One year is not a trend.** Last year's growth, especially a very high figure, is unlikely to
  repeat for 10 years.
- **Single year of cash flow.** Free cash flow can swing from year to year. The app warns when it
  is negative or under 40% of operating cash flow, because heavy spending makes it a shaky base.
- **Sensitive assumptions.** The terminal value is usually more than half of the total, so the 2.5%
  long run growth and the discount rate matter a lot. The discount rate is one choice for every
  company; it does not adjust for each company's risk.
- **Search range.** Answers outside -50% to 100% a year show as no answer.
- **Data.** Prices come from Yahoo Finance and can be delayed. Revenue and cash flow are trailing
  twelve months built from SEC 10-K and 10-Q filings.
- **The number check is narrow.** It catches invented digits, but not numbers written as words
  ("double") or a wrong claim made with correct numbers.
- This is a learning project, not investment advice.
