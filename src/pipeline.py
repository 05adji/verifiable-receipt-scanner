from pathlib import Path
from typing import Literal
from pydantic import BaseModel
from src.domain.schemas import ReceiptData
from src.domain.verifier import VerificationResult, verify_receipt
from src.extractors.vision_api import extract_with_vision_api
from src.preprocessing.cache import get_image_sha256, load_from_cache, save_to_cache
from src.preprocessing.image_gate import check_and_prepare_image


class PipelineOutput(BaseModel):
    status: Literal["VERIFIED", "NEEDS_HUMAN_REVIEW", "REJECTED_BLUR"]
    blur_score: float
    from_cache: bool = False
    retried: bool = False
    receipt: ReceiptData | None = None
    verification: VerificationResult | None = None
    message: str = ""


def process_receipt(image_path: str | Path, use_cache: bool = True) -> PipelineOutput:
    """Alur lengkap: Cek Buram -> Cache -> Vision AI -> Math Verifier -> Maks 1x Retry."""
    gate = check_and_prepare_image(image_path)
    if not gate.accepted:
        return PipelineOutput(
            status="REJECTED_BLUR",
            blur_score=gate.blur_score,
            message=gate.reason,
        )

    cache_key = get_image_sha256(gate.image_bytes)
    cached = load_from_cache(cache_key) if use_cache else None

    if cached is not None:
        receipt = ReceiptData.model_validate(cached)
        from_cache = True
    else:
        receipt = extract_with_vision_api(gate.image_bytes)
        from_cache = False

    verification = verify_receipt(receipt)
    retried = False

    # Maksimal 1x Targeted Retry jika hitungan pertama meleset (dan bukan dari cache)
    if not verification.is_valid and not from_cache:
        retried = True
        feedback = "\n".join(verification.errors)
        receipt = extract_with_vision_api(gate.image_bytes, correction_feedback=feedback)
        verification = verify_receipt(receipt)

    # Simpan hasil final ke cache agar pemindaian ulang berikutnya langsung cepat
    if not from_cache:
        save_to_cache(cache_key, receipt.model_dump())

    status = "VERIFIED" if verification.is_valid else "NEEDS_HUMAN_REVIEW"
    message = "Semua hitungan cocok." if verification.is_valid else "; ".join(verification.errors)

    return PipelineOutput(
        status=status,
        blur_score=gate.blur_score,
        from_cache=from_cache,
        retried=retried,
        receipt=receipt,
        verification=verification,
        message=message,
    )