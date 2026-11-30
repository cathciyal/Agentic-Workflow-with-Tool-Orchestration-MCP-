VAT = 0.19

def cart_total(prices: list[float]) -> float:
    return round(sum(prices) * (1 + VAT), 2)

def valid_quantity(qty: int) -> bool:
    return 1 <= qty <= 99                # BUG: spec says max 10