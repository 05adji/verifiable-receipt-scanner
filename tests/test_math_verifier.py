from src.domain.schemas import ReceiptData
from src.domain.verifier import verify_receipt


def _valid_receipt() -> ReceiptData:
    return ReceiptData(
        items=[{"name": "Air Mineral", "qty": 2, "unit_price": 8000, "line_total": 16000}],
        subtotal=16000,
        tax=1920,
        tax_mode="exclusive",
        rounding=-20,
        total=17900,
        cash_paid=20000,
        change=2100,
    )


def test_valid_exclusive_receipt_passes():
    res = verify_receipt(_valid_receipt())
    assert res.is_valid is True
    assert res.errors == []


def test_inclusive_tax_mode_does_not_double_count_tax():
    receipt = ReceiptData(
        items=[{"name": "Kopi", "qty": 1, "unit_price": 60000, "line_total": 60000}],
        subtotal=60000,
        tax=5455,
        tax_mode="inclusive",
        total=60000,
    )
    res = verify_receipt(receipt)
    assert res.is_valid is True


def test_catches_line_item_and_total_errors():
    bad = _valid_receipt().model_copy(update={"total": 17920})
    res = verify_receipt(bad)
    assert res.is_valid is False
    assert len(res.errors) == 2  # Grand total salah dan kembalian ikut salah