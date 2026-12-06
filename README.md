# 🧾 Verifiable Receipt Scanner (Pemindai Struk Anti-Salah Hitung)

Sistem ekstraksi struk belanja Indonesia berbasis Vision AI yang dipasangkan dengan **Deterministic Math Verifier** (Python) agar AI tidak pernah bisa mengarang angka tanpa terdeteksi.

![Demo Aplikasi](docs/demo.gif)

## 🎯 Masalah yang Diselesaikan
Model AI pembaca gambar sering keliru membaca angka struk belanja Indonesia (seperti spasi nyasar `"8. 000"`, format Rupiah `"Rp 16.000"`, atau pembulatan negatif `"(20)"`). Proyek ini memisahkan tugas secara tegas:
- **AI (Vision / SLM):** Membaca teks dan struktur barang dari foto struk.
- **Kode Python Deterministik:** Memvalidasi 4 aturan matematika (`harga x qty = total baris`, `jumlah item = subtotal`, `grand total` sesuai `tax_mode` `exclusive`/`inclusive`/`none` + `rounding`, serta `tunai - total = kembalian`).

## 🧭 Arsitektur Sistem

```mermaid
flowchart LR
    A["Foto Struk"] --> B["Cek Buram & Resize (OpenCV)"]
    B -- "Skor < 60" --> C["REJECTED_BLUR"]
    B -- "Tajam" --> D["Disk Cache (SHA-256)"]
    D -- "Cache Hit" --> G["Math Verifier (4 Aturan)"]
    D -- "Cache Miss" --> E["Vision AI (Gemini + Auto-Fallback)"]
    E --> F["Parser Rupiah & Pydantic v2"]
    F --> G
    G -- "Cocok" --> H["VERIFIED"]
    G -- "Selisih (Maks 1x)" --> I["Targeted Retry ke AI"]
    I --> G
    G -- "Tetap Selisih" --> J["NEEDS_HUMAN_REVIEW"]
```

## 📊 Hasil Benchmark (25 Struk CORD Indonesia + 6 Foto Rusak)

| Metrik | Baseline (RapidOCR + Regex) | Sistem AI + Math Verifier |
| :--- | :---: | :---: |
| **Exact Match (Total)** | 10 / 25 (40.0%) | **20 / 25 (80.0%)** |
| **Arithmetic Consistency Rate** | 25 / 25 (100.0%)* | 18 / 25 (72.0%) |
| **Abstention Precision (Foto Buram)** | N/A | 6 / 10 (60.0%) |
| **Rata-rata Latensi / Struk** | 2.09 detik | 19.26 detik |

*\*Catatan Baseline: Nilai 100% muncul karena Baseline hanya mengambil total tanpa mengekstrak rincian item, sehingga aturan pengecekan baris terlewati.*

## 🔍 Analisis 3 Kasus Gagal & Batasan Sistem
1. **Ambiguitas `tax_mode` (`receipt_001` & struk Tomoro Coffee):** Ketika struk mencantumkan teks *"All price are inclusive Tax"* tetapi memecah `Subtotal + Tax = Total`, AI sempat salah memilih `inclusive` sehingga *Math Verifier* menandainya `NEEDS_HUMAN_REVIEW`.
2. **False Rejection pada Foto Tinta Tipis (`receipt_002`, `005`, `013`):** Ambang `blur_threshold = 60.0` terlalu ketat untuk kertas struk termal beresolusi rendah (skor `18.6`–`46.8`), menurunkan *Abstention Precision* menjadi `60.0%`.
3. **Arithmetically Valid, Semantically Wrong:** Pada kasus modifier menu tanpa harga (misal `+No Topping`), AI sempat memindahkan angka pajak `2.000` ke baris modifier—secara kalkulator tetap cocok (`20.000 + 2.000 = 22.000`), sehingga lolos `VERIFIED` meski letak field-nya keliru.

## ⚖️ Trade-off Teknis
- **Akurasi vs Latensi (Auto Model Fallback):** Mencoba `gemini-3.8-flash` terlebih dahulu lalu otomatis pindah ke `gemini-3.5-flash-lite` saat limit `429`/`503` menjaga tingkat keberhasilan, dengan konsekuensi latensi rata-rata naik ke `19.26` detik.
- **Cloud API vs Lokal Offline (`local_hybrid.py`):** Tersedia jalur alternatif RapidOCR + Ollama (`qwen2.5:3b`) yang 100% gratis dan privat di GPU 4 GB VRAM, namun membutuhkan waktu inferensi lokal lebih lama.

## 🚀 Cara Menjalankan
```bash
# 1. Pasang dependensi & siapkan .env dari .env.example
cp .env.example .env

# 2. Jalankan Unit Test (tanpa kuota API)
pytest -v

# 3. Jalankan Demo Streamlit
python -m streamlit run app/streamlit_demo.py

# 4. Atau jalankan Backend FastAPI
uvicorn src.api.main:app --reload
```