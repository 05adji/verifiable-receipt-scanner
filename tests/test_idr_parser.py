import pytest
from src.domain.schemas import ReceiptData, parse_idr_int


def test_parse_rupiah_formats():
    assert parse_idr_int("Rp 16.000") == 16000
    assert parse_idr_int("8. 000") == 8000
    assert parse_idr_int("16.000,00") == 16000
    assert parse_idr_int("(20)") == -20
    assert parse_idr_int("-500") == -500


def test_parse_invalid_raises_error():
    with pytest.raises(ValueError):
        parse_idr_int("gratis")
    with pytest.raises(ValueError):
        parse_idr_int("   ")


def test_receipt_data_auto_cleans_strings():
    receipt = ReceiptData(
        items=[{"name": "Air Mineral", "qty": 2, "unit_price": "8. 000", "line_total": "Rp 16.000"}],
        subtotal="16.000",
        tax="1.920",
        tax_mode="exclusive",
        rounding="(20)",
        total="17.900",
    )
    assert receipt.items[0].unit_price == 8000
    assert receipt.rounding == -20
    assert receipt.total == 17900