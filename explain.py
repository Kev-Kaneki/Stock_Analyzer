"""Asks a language model to explain one company in plain words, using only numbers from Python.

The model may only repeat facts we give it. If its answer contains any number that is not in
those facts, we ask once more, and if it happens again we show a plain template instead.
"""

import re
from pathlib import Path

import httpx

ENV_FILE = Path(__file__).parent / ".env"

# Used when .env does not set them: LM Studio's local server and its small Gemma model
DEFAULT_SETTINGS = {
    "MODEL_URL": "http://127.0.0.1:1234/v1",
    "MODEL_NAME": "google/gemma-4-e4b",
    "MODEL_KEY": "not-needed",
    # "none" switches off the model's hidden thinking: about 3 times faster on this laptop, and
    # Python checks every answer anyway. Leave it empty for servers that do not support it.
    "MODEL_REASONING": "none",
}

# A number like 9.5, -6.2 or 3,384 (commas allowed inside, so "3,384" is one number)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")

RULES = (
    "You explain stock valuations to a beginner. "
    "Use only the facts you are given. "
    "Write every number exactly as it appears in the facts. "
    "Do not add any other number, year or date. "
    "Write 3 or 4 short plain sentences. Do not tell anyone to buy or sell."
)


def load_settings():
    """Read NAME=value lines from .env, falling back to the defaults above."""
    settings = dict(DEFAULT_SETTINGS)
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                name, value = line.split("=", 1)
                settings[name.strip()] = value.strip()
    return settings


def percent(value):
    return f"{value * 100:.1f}%"


def billions(value):
    """Turn 148723000000 into "$149 billion", and a negative into "-$47 billion"."""
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value) / 1e9:,.0f} billion"


def facts_for(result, discount):
    """The only facts the model may use, written the way the page shows them."""
    facts = {
        "company": result["name"],
        "discount rate": percent(discount),
        "years forecast": "10",
        "growth forever after year 10": "2.5%",
        "price tag (market value plus debt minus cash)": billions(result["price_tag"]),
        "free cash flow last year": billions(result["cash_flow"]),
        "revenue growth delivered last year": percent(result["delivered"]),
    }
    if result["needed"] is None:
        facts["growth needed per year"] = "no growth rate fits"
    else:
        facts["growth needed per year"] = percent(result["needed"])
        facts["gap (delivered minus needed)"] = percent(result["gap"])
    if result["warnings"]:
        facts["warnings"] = " ".join(result["warnings"])
    return facts


def numbers_in(text):
    """Every number in a piece of text, as a float. Signs are ignored, so -6.2 counts as 6.2."""
    return {float(match.replace(",", "")) for match in NUMBER.findall(text)}


def made_up_numbers(text, facts):
    """Numbers in the text that do not appear anywhere in the facts, smallest first."""
    allowed = set()
    for value in facts.values():
        allowed |= numbers_in(value)
    return sorted(numbers_in(text) - allowed)


def request_body(settings, messages):
    """What we send to the model server."""
    body = {"model": settings["MODEL_NAME"], "messages": messages, "temperature": 0.2}
    if settings["MODEL_REASONING"]:
        body["reasoning_effort"] = settings["MODEL_REASONING"]
    return body


def ask_model(messages):
    """Send the messages to an OpenAI compatible server and return its reply text."""
    settings = load_settings()
    response = httpx.post(
        settings["MODEL_URL"] + "/chat/completions",
        headers={"Authorization": "Bearer " + settings["MODEL_KEY"]},
        json=request_body(settings, messages),
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def template(facts):
    """A plain explanation built only from the facts, used when the model cannot be trusted."""
    name = facts["company"]
    rate = facts["discount rate"]
    if "gap (delivered minus needed)" in facts:
        text = (
            f"At a {rate} discount rate, the price of {name} needs free cash flow to grow "
            f"{facts['growth needed per year']} a year for 10 years. "
            f"Last year its revenue grew {facts['revenue growth delivered last year']}, "
            f"a gap of {facts['gap (delivered minus needed)']}."
        )
    else:
        text = f"At a {rate} discount rate, no growth rate makes the price of {name} add up."
    if "warnings" in facts:
        text += " " + facts["warnings"]
    return text


def explain(result, discount, ask=ask_model):
    """Explain one company. Returns the text and where it came from: "model" or "template"."""
    facts = facts_for(result, discount)
    fact_lines = "\n".join(f"- {name}: {value}" for name, value in facts.items())
    messages = [
        {"role": "system", "content": RULES},
        {
            "role": "user",
            "content": "Facts:\n" + fact_lines + "\n\nExplain what the price implies.",
        },
    ]

    for attempt in range(2):
        try:
            text = ask(messages)
        except httpx.HTTPError:
            break  # model not running or not reachable, so go straight to the template
        invented = made_up_numbers(text, facts)
        if not invented:
            return {"text": text, "source": "model"}
        # Tell the model what it got wrong and give it one more try
        messages = messages + [
            {"role": "assistant", "content": text},
            {
                "role": "user",
                "content": f"These numbers are not in the facts: {invented}. "
                "Rewrite using only numbers from the facts.",
            },
        ]

    return {"text": template(facts), "source": "template"}
