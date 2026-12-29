"""Downloads each company's recent 8-K filings from SEC EDGAR into events.json.

A company must file an 8-K within days of a major event. Each filing lists numbered items that
say what kind of event it was. Run after fetch_data.py with: uv run python fetch_events.py
"""

import datetime as dt
import json
from pathlib import Path

import httpx

from companies import load_companies

EVENTS_FILE = Path(__file__).parent / "events.json"
HEADERS = {"User-Agent": "Mozilla/5.0 generic-research-client"}
DAYS_BACK = 365

# Plain names for the 8-K items we show. 9.01 (attached documents) is left out on purpose.
ITEM_NAMES = {
    "1.01": "entered a material agreement",
    "1.02": "ended a material agreement",
    "2.01": "completed an acquisition or sale of assets",
    "2.02": "reported quarterly or annual results",
    "2.03": "took on a material financial obligation",
    "2.05": "announced exit or restructuring costs",
    "2.06": "reported a material impairment",
    "3.02": "sold unregistered shares",
    "5.02": "changed directors or officers, or their pay",
    "5.03": "changed its articles or bylaws",
    "5.07": "reported shareholder vote results",
    "7.01": "shared information with investors (Regulation FD)",
    "8.01": "reported other events",
}


def recent_8ks(cik):
    """The company's 8-K filings from the past year, newest first."""
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    recent = httpx.get(url, headers=HEADERS, timeout=60).json()["filings"]["recent"]
    cutoff = (dt.date.today() - dt.timedelta(days=DAYS_BACK)).isoformat()

    events = []
    for i, form in enumerate(recent["form"]):
        date = recent["filingDate"][i]
        if form != "8-K" or date < cutoff:
            continue
        items = [ITEM_NAMES[code] for code in recent["items"][i].split(",") if code in ITEM_NAMES]
        if not items:
            continue
        folder = recent["accessionNumber"][i].replace("-", "")
        events.append(
            {
                "date": date,
                "items": items,
                "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{folder}/"
                + recent["primaryDocument"][i],
            }
        )
    return events


if __name__ == "__main__":
    all_events = {}
    for symbol, company in load_companies().items():
        all_events[symbol] = recent_8ks(company["cik"])
        print(symbol, len(all_events[symbol]), "events")
    EVENTS_FILE.write_text(json.dumps(all_events, indent=1), encoding="utf-8")
