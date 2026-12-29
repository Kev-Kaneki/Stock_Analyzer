"""Discounted cash flow math: what a company is worth, and the growth a price implies."""

# After year 10 we assume the company grows slowly forever, about like the economy
LONG_RUN_GROWTH = 0.025
YEARS = 10


def company_value(cash_flow, growth, discount, long_run=LONG_RUN_GROWTH):
    """Today's value of 10 years of growing cash flow, plus long run growth (2.5%) forever after."""
    total = 0
    for year in range(1, YEARS + 1):
        future_cash = cash_flow * (1 + growth) ** year
        total += future_cash / (1 + discount) ** year

    # Terminal value: every year after year 10, valued at year 10, then brought back to today
    last_cash = cash_flow * (1 + growth) ** YEARS
    terminal = last_cash * (1 + long_run) / (discount - long_run)
    total += terminal / (1 + discount) ** YEARS

    return total


# The range of yearly growth we search: from shrinking 50% a year to doubling every year
LOWEST_GROWTH = -0.50
HIGHEST_GROWTH = 1.00
ROUNDS = 100


def growth_needed(price_tag, cash_flow, discount, long_run=LONG_RUN_GROWTH):
    """The yearly growth over the next 10 years that makes the company worth its price tag.

    Returns None if cash flow is zero or negative, or if no growth in our range fits.
    """
    if cash_flow <= 0:
        return None

    low = LOWEST_GROWTH
    high = HIGHEST_GROWTH

    # If even the lowest growth is worth more than the price, or the highest is worth less, no answer fits
    if company_value(cash_flow, low, discount, long_run) > price_tag:
        return None
    if company_value(cash_flow, high, discount, long_run) < price_tag:
        return None

    for round_number in range(ROUNDS):
        middle = (low + high) / 2
        if company_value(cash_flow, middle, discount, long_run) < price_tag:
            low = middle
        else:
            high = middle

    return (low + high) / 2


# Warn when free cash flow keeps less than this share of operating cash flow
LOW_CASH_SHARE = 0.40


def compare(company, discount):
    """Growth the price needs against growth the company delivered last year."""
    price_tag = company["marketCap"] + company["debt"] - company["cash"]
    cash_flow = company["fcf"]
    needed = growth_needed(price_tag, cash_flow, discount)
    delivered = company["growth"] / 100

    if needed is None:
        gap = None
    else:
        gap = delivered - needed

    warnings = []
    if cash_flow < 0:
        warnings.append("Free cash flow is negative, so no growth rate can justify the price.")
    elif cash_flow < LOW_CASH_SHARE * company["ocf"]:
        warnings.append(
            "Free cash flow is under 40% of operating cash flow, so heavy spending makes it a shaky base."
        )

    return {
        "symbol": company["symbol"],
        "name": company["name"],
        "price_tag": price_tag,
        "cash_flow": cash_flow,
        "needed": needed,
        "delivered": delivered,
        "gap": gap,
        "warnings": warnings,
        "discount": discount,
    }


# CAPM: a riskier stock (higher beta) gets a higher discount rate.
# The market premium is an assumption, not data: common textbook choices are about 4% to 6%.
MARKET_PREMIUM = 0.05
# Same limits as the page's slider. Below 2.5% the terminal value formula would break.
LOWEST_DISCOUNT = 0.06
HIGHEST_DISCOUNT = 0.20


def capm_discount(beta, risk_free):
    """Discount rate for one company: risk free rate plus beta times the market premium.

    Kept between 6% and 20%, because betas measured over two years can be noisy.
    """
    rate = risk_free + beta * MARKET_PREMIUM
    return min(max(rate, LOWEST_DISCOUNT), HIGHEST_DISCOUNT)


# The assumptions the sensitivity table tries, around our defaults of 10% and 2.5%
SENSITIVITY_DISCOUNTS = [0.08, 0.10, 0.12]
SENSITIVITY_LONG_RUN = [0.02, 0.025, 0.03]


def sensitivity(company):
    """Growth needed for every mix of discount rate and long run growth, one row per discount."""
    price_tag = company["marketCap"] + company["debt"] - company["cash"]
    rows = []
    for discount in SENSITIVITY_DISCOUNTS:
        needed = [
            growth_needed(price_tag, company["fcf"], discount, long_run)
            for long_run in SENSITIVITY_LONG_RUN
        ]
        rows.append({"discount": discount, "needed": needed})
    return {"long_run": SENSITIVITY_LONG_RUN, "rows": rows}
