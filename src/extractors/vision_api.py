import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from src.domain.schemas import ReceiptData
from src.preprocessing.cache import call_with_backoff

load_dotenv()

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

SYSTEM_PROMPT = (
    "Kamu adalah sistem ekstraksi struk belanja Indonesia. "
    "Baca seluruh barang, harga satuan, jumlah (qty), subtotal, PPN/pajak, "
    "pembulatan (jika dalam tanda kurung seperti '(20)', anggap minus -20), dan total akhir. "
    "Tentukan tax_mode: 'exclusive' jika pajak ditambahkan ke subtotal, "
    "'inclusive' jika harga barang sudah termasuk pajak, atau 'none' jika tidak ada pajak. "
    "Tulis semua nominal sebagai angka bulat Rupiah tanpa titik/Rp."
)


def extract_with_vision_api(
    image_bytes: bytes,
    model_name: str = DEFAULT_MODEL,
    correction_feedback: str | None = None,
) -> ReceiptData:
    """Kirim bytes foto JPEG ke Gemini API dengan output JSON ketat sesuai ReceiptData."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_free_api_key_here":
        raise RuntimeError("GEMINI_API_KEY belum diisi di file .env!")

    client = genai.Client(api_key=api_key,
        http_options=types.HttpOptions(timeout=45_000),
    )

    prompt = SYSTEM_PROMPT
    if correction_feedback:
        prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            "PERBAIKAN WAJIB: Pembacaan sebelumnya gagal cek matematika dengan pesan:\n"
            "Baris modifier seperti '+No Topping', 'No Sugar', atau 'Less Ice' tanpa harga adalah catatan menu, bukan barang terpisah. Jangan pernah memindahkan nilai 'Tax'/'PPN' ke baris barang.\n"
            f"{correction_feedback}\n"
            "Periksa ulang angka di foto struk dengan teliti dan perbaiki field yang salah."
        )

    def _call_model(target_model: str):
        return client.models.generate_content(
            model=target_model,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ReceiptData,
                thinking_config=types.ThinkingConfig(
                    thinking_level=types.ThinkingLevel.LOW
                ),
            ),
        )

    tahap = "RETRY (koreksi)" if correction_feedback else "PERCOBAAN 1"
    print(f"-> Mengirim foto ke {model_name} ({tahap})...", flush=True)

    try:
        # Coba model utama (cukup 1x backoff agar tidak menunggu terlalu lama)
        response = call_with_backoff(lambda: _call_model(model_name), max_retries=1)
    except Exception as exc:
        msg = str(exc).lower()
        is_busy = any(code in msg for code in ("429", "503", "504", "unavailable", "deadline"))
        if is_busy and model_name != FALLBACK_MODEL:
            print(f"-> {model_name} sedang penuh, beralih otomatis ke {FALLBACK_MODEL}...", flush=True)
            response = call_with_backoff(lambda: _call_model(FALLBACK_MODEL), max_retries=2)
        else:
            raise

    return ReceiptData.model_validate_json(response.text)

    tahap = "RETRY (koreksi)" if correction_feedback else "PERCOBAAN 1"
    print(f"-> Mengirim foto ke Gemini ({tahap})...", flush=True)
    response = call_with_backoff(_request)
    return ReceiptData.model_validate_json(response.text)