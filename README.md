# Stock Analyzer

![Tests](https://github.com/Kev-Kaneki/Stock_Analyzer/actions/workflows/tests.yml/badge.svg)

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
6. **Sensitivity.** For any company, growth needed at discount rates of 8%, 10% and 12% against
   long run growth of 2%, 2.5% and 3%.
7. **Compare picks with AI.** Pick up to 4 companies. Python builds a numbered list of facts, each
   with a source, and the model must tag every paragraph with the facts it uses, like [S3]. Code
   rejects the answer if it uses a number not in the facts, a tag that does not exist, or a number
   that is not in the source its sentence cites. One retry, then a plain list of the facts.

8. **Discount rate per company (optional).** Switch on CAPM and each company gets its own rate:
   risk free rate (10-year Treasury yield) plus beta times the market premium, so riskier stocks
   need more growth.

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
uv run python fetch_events.py  # refresh events.json (8-K filings) from SEC EDGAR
```

## Where every number comes from

| Data | Source | Link shown in the app |
|---|---|---|
| Share price, past year of prices | Yahoo Finance | finance.yahoo.com quote page |
| Revenue, cash flow, cash, debt, shares | SEC 10-K and 10-Q filings (XBRL company facts) | Company's SEC EDGAR page |
| Recent events | SEC Form 8-K filings, past 365 days | Each filing on SEC EDGAR |
| Beta, 10-year Treasury yield | Yahoo Finance (beta measured against the S&P 500 over two years) | Company's Yahoo Finance page |
| Growth needed, gap, sensitivity, price moves, CAPM rates | Calculated by this app from the data above | Company's SEC EDGAR page |

## Files

| File | What it does |
|---|---|
| `fetch_data.py` | Downloads prices and SEC filings and writes `market.json` |
| `market.json` | Saved company data, so the app works offline |
| `companies.py` | Loads the companies from `market.json` |
| `valuation.py` | All finance math: `company_value`, `growth_needed`, `compare` |
| `explain.py` | Model explanations and the invented number check |
| `fetch_events.py` | Downloads recent 8-K filings and writes `events.json` |
| `events.json` | Saved 8-K events, so the comparison works offline |
| `compare.py` | AI comparison of picked companies, with sources and citation checks |
| `server.py` | FastAPI server: the page and the `/api/...` endpoints |
| `static/` | The page: HTML, CSS, and JavaScript that draws the tables and SVG charts |
| `test_*.py` | pytest tests, using fixed sample companies and fake models |

## Limits

- **Apples and oranges.** Growth needed is for free cash flow; growth delivered is revenue.
  They often move together, but not always.
- **One year is not a trend.** Last year's growth, especially a very high figure, is unlikely to
  repeat for 10 years.
- **Single year of cash flow.** Free cash flow can swing from year to year. The app warns when it
  is negative or under 40% of operating cash flow, because heavy spending makes it a shaky base.
- **Sensitive assumptions.** The terminal value is usually more than half of the total, so the 2.5%
  long run growth and the discount rate matter a lot.
- **CAPM inputs.** With CAPM switched on, each rate is the 10-year Treasury yield plus beta times
  a 5% market premium. The premium is an assumption, and betas measured over two years are noisy
  (Coca-Cola's is slightly negative), so rates are kept between 6% and 20%.
- **Search range.** Answers outside -50% to 100% a year show as no answer.
- **Data.** Prices come from Yahoo Finance and can be delayed. Revenue and cash flow are trailing
  twelve months built from SEC 10-K and 10-Q filings.
- **The number check is narrow.** It catches invented digits, but not numbers written as words
  ("double") or a wrong claim made with correct numbers and sources.
- **8-K filings say what happened, not whether it was good.** The app reports "reported results
  on this date", never "strong results".
- **Price moves are approximate.** Saved prices are every third trading day, so the "biggest
  short rise and fall" are moves across a few days, not single days.
- This is a learning project, not investment advice.
