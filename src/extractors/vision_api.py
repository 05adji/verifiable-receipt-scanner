import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from src.domain.schemas import ReceiptData
from src.preprocessing.cache import call_with_backoff

load_dotenv()

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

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
) -> ReceiptData:
    """Kirim bytes foto JPEG ke Gemini API dengan output JSON ketat sesuai ReceiptData."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_free_api_key_here":
        raise RuntimeError("GEMINI_API_KEY belum diisi di file .env!")

    client = genai.Client(api_key=api_key)

    def _request():
        return client.models.generate_content(
            model=model_name,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
                SYSTEM_PROMPT,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ReceiptData,
                temperature=0.0,
            ),
        )

    response = call_with_backoff(_request)
    return ReceiptData.model_validate_json(response.text)