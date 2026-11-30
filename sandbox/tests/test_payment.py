from src.payment import can_refund, accepted_currency, fee

def test_refund_limit():
    assert can_refund(100, 100) is True
    assert can_refund(100, 105) is False

def test_currency():
    assert accepted_currency("eur") is True
    assert accepted_currency("USD") is False

def test_fee():
    assert fee(100) == 2.0
    assert fee(10) == 0.5