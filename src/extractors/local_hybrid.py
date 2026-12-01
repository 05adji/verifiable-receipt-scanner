import json
import httpx
from pathlib import Path
from rapidocr_onnxruntime import RapidOCR
from src.domain.schemas import ReceiptData

_ocr = RapidOCR()
OLLAMA_URL = "http://localhost:11434/api/generate"


def extract_with_local_hybrid(
    image_path: str | Path,
    model: str = "qwen2.5:3b",
) -> ReceiptData:
    """Baca teks pakai RapidOCR, lalu rapikan jadi JSON pakai SLM lokal."""
    ocr_result, _ = _ocr(str(image_path))
    raw_text = "\n".join(row[1] for row in (ocr_result or []) if row and len(row) >= 2)

    prompt = (
        "Ubah teks struk belanja Indonesia berikut menjadi JSON valid sesuai format:\n"
        '{"merchant": str|null, "items": [{"name": str, "qty": int, "unit_price": int|null, "line_total": int}], '
        '"subtotal": int|null, "tax": int, "tax_mode": "exclusive"|"inclusive"|"none", '
        '"rounding": int, "total": int, "cash_paid": int|null, "change": int|null}\n'
        "Semua harga harus angka bulat Rupiah. Balas HANYA JSON tanpa teks tambahan.\n\n"
        f"TEKS STRUK:\n{raw_text}"
    )

    resp = httpx.post(
        OLLAMA_URL,
        json={
            "model": model,
            "prompt": prompt,
            "format": "json",
            "stream": False,
            "options": {
                "temperature": 0,
                "num_ctx": 2048,
                "num_predict": 512,
            },
        },
        timeout=180.0,
    )
    resp.raise_for_status()
    payload = json.loads(resp.json()["response"])
    return ReceiptData.model_validate(payload)