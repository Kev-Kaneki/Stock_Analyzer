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
