from src.cart import cart_total, valid_quantity

def test_vat():
    assert cart_total([100]) == 119.0

def test_max_quantity():
    assert valid_quantity(10) is True
    assert valid_quantity(11) is False

def test_empty_cart():
    assert cart_total([]) == 0