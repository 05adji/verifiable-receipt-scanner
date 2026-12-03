from pathlib import Path
from PIL import Image, ImageDraw
import src.pipeline as pipeline
from src.domain.schemas import ReceiptData


def _make_image(path: Path, sharp: bool) -> Path:
    """Buat foto uji sementara: bergaris kontras (tajam) atau polos (buram)."""
    img = Image.new("RGB", (300, 300), "white")
    if sharp:
        draw = ImageDraw.Draw(img)
        for y in range(20, 280, 25):
            draw.rectangle([20, y, 280, y + 10], fill="black")
    img.save(path, format="JPEG")
    return path


def test_blurry_image_rejected_without_calling_api(tmp_path, monkeypatch):
    blur_img = _make_image(tmp_path / "blur.jpg", sharp=False)

    def _fail_if_called(*args, **kwargs):
        raise AssertionError("API tidak boleh dipanggil untuk foto buram!")

    monkeypatch.setattr(pipeline, "extract_with_vision_api", _fail_if_called)
    out = pipeline.process_receipt(blur_img, use_cache=False)

    assert out.status == "REJECTED_BLUR"


def test_targeted_retry_fixes_math_error(tmp_path, monkeypatch):
    sharp_img = _make_image(tmp_path / "sharp.jpg", sharp=True)

    wrong = ReceiptData(
        items=[{"name": "Air Mineral", "qty": 2, "unit_price": 8000, "line_total": 16000}],
        subtotal=16000, tax=1920, tax_mode="exclusive", rounding=-20, total=17920,
    )
    fixed = wrong.model_copy(update={"total": 17900})
    answers = iter([wrong, fixed])

    monkeypatch.setattr(pipeline, "extract_with_vision_api", lambda *a, **kw: next(answers))
    out = pipeline.process_receipt(sharp_img, use_cache=False)

    assert out.status == "VERIFIED"
    assert out.retried is True
    assert out.receipt.total == 17900


def test_max_one_retry_falls_back_to_human_review(tmp_path, monkeypatch):
    sharp_img = _make_image(tmp_path / "still_wrong.jpg", sharp=True)
    always_wrong = ReceiptData(
        items=[{"name": "Air Mineral", "qty": 2, "unit_price": 8000, "line_total": 16000}],
        subtotal=16000, tax=1920, tax_mode="exclusive", rounding=-20, total=17920,
    )

    calls = {"count": 0}

    def _fake_ai(*args, **kwargs):
        calls["count"] += 1
        return always_wrong

    monkeypatch.setattr(pipeline, "extract_with_vision_api", _fake_ai)
    out = pipeline.process_receipt(sharp_img, use_cache=False)

    assert out.status == "NEEDS_HUMAN_REVIEW"
    assert out.retried is True
    assert calls["count"] == 2  # 1x percobaan awal + maksimal 1x retry