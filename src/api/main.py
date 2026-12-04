import os
import tempfile
import time
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from src.pipeline import process_receipt

app = FastAPI(
    title="Verifiable Receipt Scanner API",
    version="1.0.0",
    description="API pemindai struk belanja dengan verifikasi matematika deterministik.",
)

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_BYTES = 5 * 1024 * 1024  # Maksimal 5 MB


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/v1/scan-receipt")
async def scan_receipt(file: UploadFile = File(...)):
    # 1. Validasi tipe file gambar
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Tipe file tidak didukung ({file.content_type}). Gunakan JPG, PNG, atau WEBP.",
        )

    contents = await file.read()

    # 2. Validasi ukuran file (tidak kosong dan maksimal 5 MB)
    if not contents:
        raise HTTPException(status_code=400, detail="File gambar kosong.")
    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Ukuran gambar terlalu besar. Maksimal 5 MB.",
        )

    # 3. Simpan sementara di disk Windows, tutup file dulu, lalu jalankan pipeline
    suffix = Path(file.filename or "receipt.jpg").suffix or ".jpg"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(contents)
        tmp.close()  # Penting di Windows agar file bisa dibuka oleh Pillow/OpenCV

        t0 = time.perf_counter()
        result = process_receipt(tmp.name)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
    finally:
        if os.path.exists(tmp.name):
            os.remove(tmp.name)

    return {
        "status": result.status,
        "processing_ms": elapsed_ms,
        "blur_score": result.blur_score,
        "from_cache": result.from_cache,
        "retried": result.retried,
        "message": result.message,
        "receipt": result.receipt.model_dump() if result.receipt else None,
    }