"""Compares the picked companies with a language model, citing a source for every fact.

Python builds a numbered list of facts, each with a source (an SEC filing, Yahoo Finance prices,
or this app's own calculation). The model may only use those facts and must tag them, like [S3].
Its answer is rejected if it uses a number or a tag that is not in the list.
"""

import json
import re
from pathlib import Path

import httpx

from explain import ask_model, made_up_numbers, numbers_in, percent
from valuation import compare

EVENTS_FILE = Path(__file__).parent / "events.json"
MAX_COMPANIES = 4
EVENTS_PER_COMPANY = 4

# A source tag in the model's answer, like [S12]
TAG = re.compile(r"\[(S\d+)\]")

RULES = (
    "You compare companies for a beginner investor. Use only the numbered facts you are given. "
    "End every sentence with the tag of the fact it uses, like [S1]. "
    "Write every number exactly as it appears in the facts. "
    "Do not add any other number, date, event or source. "
    "An SEC filing shows that an event happened, not whether it was good or bad, so do not guess. "
    "Write one short paragraph per company, then one paragraph on what could change the "
    "comparison. Do not tell anyone to buy or sell."
)


def load_events():
    """8-K events saved by fetch_events.py, or none if the file does not exist yet."""
    if not EVENTS_FILE.exists():
        return {}
    return json.loads(EVENTS_FILE.read_text(encoding="utf-8"))


def biggest_moves(history):
    """The biggest rise and fall between two price points next to each other (a few days apart).

    Each is (change, start date, end date).
    """
    dates, prices = history["d"], history["v"]
    changes = [
        (prices[i] / prices[i - 1] - 1, dates[i - 1], dates[i]) for i in range(1, len(prices))
    ]
    return max(changes), min(changes)


def build_sources(companies, symbols, discounts, events):
    """A numbered list of facts about the picked companies, each with where it came from."""
    sources = []

    def add(text, label, url):
        sources.append({"id": f"S{len(sources) + 1}", "text": text, "label": label, "url": url})

    for symbol in symbols:
        company = companies[symbol]
        discount = discounts[symbol]  # each company can have its own rate (CAPM)
        result = compare(company, discount)
        name = company["name"]
        sec = f"https://www.sec.gov/edgar/browse/?CIK={company['cik']}"
        yahoo = f"https://finance.yahoo.com/quote/{symbol}"
        calculation = f"{symbol}: calculated by this app from SEC filings and Yahoo Finance prices"

        # What the price needs, what the company delivered, and what would change the picture
        rate = percent(discount)
        if result["needed"] is None:
            add(
                f"{name}: no growth rate fits the price at a {rate} discount rate.",
                calculation,
                sec,
            )
        else:
            add(
                f"{name}: at a {rate} discount rate, the price needs free cash flow to grow "
                f"{percent(result['needed'])} a year for 10 years.",
                calculation,
                sec,
            )
        add(
            f"{name}: revenue grew {percent(result['delivered'])} over the last twelve months.",
            f"{symbol}: SEC 10-K and 10-Q filings",
            sec,
        )
        if result["gap"] is not None and result["gap"] >= 0:
            add(
                f"{name}: growth is ahead of what the price needs by {percent(result['gap'])}; "
                f"it falls behind if yearly growth drops below {percent(result['needed'])}.",
                calculation,
                sec,
            )
        elif result["gap"] is not None:
            add(
                f"{name}: growth is behind what the price needs by {percent(-result['gap'])}; "
                f"it catches up only if yearly growth rises above {percent(result['needed'])}.",
                calculation,
                sec,
            )
        for warning in result["warnings"]:
            add(f"{name}: {warning}", calculation, sec)

        # Price history: the change over the year and the biggest short moves
        prices = company["hist"]["v"]
        price_label = f"{symbol}: price history from Yahoo Finance"
        add(
            f"{name}: the share price changed {percent(prices[-1] / prices[0] - 1)} over the past "
            f"year, to ${company['price']:.2f} on {company['asOf']}.",
            price_label,
            yahoo,
        )
        rise, fall = biggest_moves(company["hist"])
        add(
            f"{name}: its biggest short rise was {percent(rise[0])}, from {rise[1]} to {rise[2]}.",
            price_label,
            yahoo,
        )
        add(
            f"{name}: its biggest short fall was {percent(-fall[0])}, from {fall[1]} to {fall[2]}.",
            price_label,
            yahoo,
        )

        # Recent events from 8-K filings
        for event in events.get(symbol, [])[:EVENTS_PER_COMPANY]:
            add(
                f"{name}: filed an 8-K on {event['date']} saying it {' and '.join(event['items'])}.",
                f"{symbol}: Form 8-K filed {event['date']}, SEC EDGAR",
                event["url"],
            )
    return sources


def check(text, sources):
    """Everything wrong with an answer. An empty list means it passed."""
    ids = {source["id"] for source in sources}
    problems = []

    unknown = sorted(set(TAG.findall(text)) - ids)
    if unknown:
        problems.append(f"these source tags do not exist: {unknown}")

    # Every paragraph must cite at least one source
    for paragraph in text.split("\n"):
        if paragraph.strip() and not TAG.search(paragraph):
            problems.append(f"this paragraph has no source tag: {paragraph.strip()[:60]}")

    # Remove the tags first, so the digits in "S12" are not mistaken for numbers
    facts = {source["id"]: source["text"] for source in sources}
    invented = made_up_numbers(TAG.sub("", text), facts)
    if invented:
        problems.append(f"these numbers are not in the facts: {invented}")

    problems += wrong_citations(text, facts)
    return problems


def wrong_citations(text, facts):
    """Claims whose numbers are not in the source they cite, like AMD's growth tagged [S2] for Nvidia.

    The text is cut at each tag: the words before a tag (or a run of tags) are the claim, and its
    numbers must appear in the facts those tags point to.
    """
    problems = []
    pieces = TAG.split(text)  # text, tag id, text, tag id, ... because TAG has one group
    claim = pieces[0]
    cited = []
    for i in range(1, len(pieces)):
        if i % 2 == 1:
            cited.append(pieces[i])
            continue
        # Words like "and" or a comma between two tags just join them, so keep collecting tags
        if pieces[i].strip(" ,.;\n") in ("", "and"):
            continue
        problems += claim_problems(claim, cited, facts)
        claim, cited = pieces[i], []
    problems += claim_problems(claim, cited, facts)
    return problems


def claim_problems(claim, cited, facts):
    allowed = set()
    for source_id in cited:
        allowed |= numbers_in(facts.get(source_id, ""))
    wrong = sorted(numbers_in(claim) - allowed)
    if cited and wrong:
        return [f"numbers {wrong} are not in the cited source {cited}: {claim.strip()[:60]}"]
    return []


def template(sources):
    """A plain list of the facts, used when the model cannot be trusted."""
    return "\n".join(f"{source['text']} [{source['id']}]" for source in sources)


def compare_picks(companies, symbols, discounts, events, ask=ask_model):
    """Compare the picked companies. Returns the text, where it came from, and the sources."""
    sources = build_sources(companies, symbols, discounts, events)
    fact_lines = "\n".join(f"[{source['id']}] {source['text']}" for source in sources)
    messages = [
        {"role": "system", "content": RULES},
        {"role": "user", "content": "Facts:\n" + fact_lines + "\n\nCompare these companies."},
    ]

    text = None
    for attempt in range(2):
        try:
            text = ask(messages)
        except httpx.HTTPError:
            break  # model not running or not reachable, so go straight to the template
        problems = check(text, sources)
        if not problems:
            break
        # Tell the model what it got wrong and give it one more try
        messages = messages + [
            {"role": "assistant", "content": text},
            {"role": "user", "content": "Problems: " + "; ".join(problems) + ". Rewrite it."},
        ]
        text = None

    links = [{"id": s["id"], "label": s["label"], "url": s["url"]} for s in sources]
    if text is None:
        return {"text": template(sources), "source": "template", "sources": links}
    return {"text": text, "source": "model", "sources": links}
