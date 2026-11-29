from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field
from src.domain.schemas import ReceiptData
from src.domain.verifier import VerificationResult, verify_receipt
from src.extractors.vision_api import extract_with_vision_api
from src.preprocessing.cache import get_image_sha256, load_from_cache, save_to_cache
from src.preprocessing.image_gate import check_and_prepare_image


class PipelineOutput(BaseModel):
    status: Literal["VERIFIED", "NEEDS_HUMAN_REVIEW", "REJECTED_BLUR"]
    blur_score: float
    from_cache: bool = False
    receipt: ReceiptData | None = None
    verification: VerificationResult | None = None
    message: str = ""


def process_receipt(image_path: str | Path) -> PipelineOutput:
    """Alur dasar: Cek Buram -> Disk Cache -> Vision AI -> Math Verifier."""
    gate = check_and_prepare_image(image_path)
    if not gate.accepted:
        return PipelineOutput(
            status="REJECTED_BLUR",
            blur_score=gate.blur_score,
            message=gate.reason,
        )

    cache_key = get_image_sha256(gate.image_bytes)
    cached = load_from_cache(cache_key)

    if cached is not None:
        receipt = ReceiptData.model_validate(cached)
        from_cache = True
    else:
        receipt = extract_with_vision_api(gate.image_bytes)
        save_to_cache(cache_key, receipt.model_dump())
        from_cache = False

    verification = verify_receipt(receipt)
    status = "VERIFIED" if verification.is_valid else "NEEDS_HUMAN_REVIEW"

    return PipelineOutput(
        status=status,
        blur_score=gate.blur_score,
        from_cache=from_cache,
        receipt=receipt,
        verification=verification,
        message="Semua hitungan cocok." if verification.is_valid else "; ".join(verification.errors),
    )