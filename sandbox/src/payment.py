def can_refund(amount: float, refund: float) -> bool:
    return refund <= amount * 1.1        # BUG: allows 10% more than paid

def accepted_currency(currency: str) -> bool:
    return currency.upper() == "EUR"

def fee(amount: float) -> float:
    return max(round(amount * 0.02, 2), 0.50)