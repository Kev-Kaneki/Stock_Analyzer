"""Discounted cash flow math: what a company is worth, and the growth a price implies."""

# After year 10 we assume the company grows slowly forever, about like the economy
LONG_RUN_GROWTH = 0.025
YEARS = 10


def company_value(cash_flow, growth, discount):
    """Today's value of 10 years of growing cash flow, plus 2.5% growth forever after."""
    total = 0
    for year in range(1, YEARS + 1):
        future_cash = cash_flow * (1 + growth) ** year
        total += future_cash / (1 + discount) ** year

    # Terminal value: every year after year 10, valued at year 10, then brought back to today
    last_cash = cash_flow * (1 + growth) ** YEARS
    terminal = last_cash * (1 + LONG_RUN_GROWTH) / (discount - LONG_RUN_GROWTH)
    total += terminal / (1 + discount) ** YEARS

    return total


# The range of yearly growth we search: from shrinking 50% a year to doubling every year
LOWEST_GROWTH = -0.50
HIGHEST_GROWTH = 1.00
ROUNDS = 100


def growth_needed(price_tag, cash_flow, discount):
    """The yearly growth over the next 10 years that makes the company worth its price tag.

    Returns None if cash flow is zero or negative, or if no growth in our range fits.
    """
    if cash_flow <= 0:
        return None

    low = LOWEST_GROWTH
    high = HIGHEST_GROWTH

    # If even the lowest growth is worth more than the price, or the highest is worth less, no answer fits
    if company_value(cash_flow, low, discount) > price_tag:
        return None
    if company_value(cash_flow, high, discount) < price_tag:
        return None

    for round_number in range(ROUNDS):
        middle = (low + high) / 2
        if company_value(cash_flow, middle, discount) < price_tag:
            low = middle
        else:
            high = middle

    return (low + high) / 2
