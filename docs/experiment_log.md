# Experiment Log — Verifiable Receipt Scanner

## Eksperimen 1: Baseline (RapidOCR + Regex Sederhana) — Hari 5
- **Dataset**: 25 struk CORD Indonesia (`data/golden_set/labels.jsonl`)
- **Exact Match (Total)**: 10 / 25 (40.0%)
- **Arithmetic Consistency Rate**: 25 / 25 (100.0%)
- **Rata-rata Latensi**: 3.07 detik/struk
- **Catatan Awal**: Regex polos sering gagal menangkap baris barang satuan dan salah menebak total ketika label pada struk tidak memakai kata `TOTAL`.


## Eksperimen 2: Sistem AI (Vision API + Math Verifier + 1x Retry) — Hari 10

### Tabel Perbandingan (25 Struk Golden Set + 6 Foto Rusak)
| Metrik | Baseline (RapidOCR+Regex) | Sistem AI + Math Verifier |
| :--- | :---: | :---: |
| Exact Match (Total) | 10 / 25 (40.0%) | 20 / 25 (80.0%) |
| Arithmetic Consistency Rate | 25 / 25 (100.0%)* | 18 / 25 (72.0%) |
| Abstention Precision (Foto Buram) | N/A | 6 / 10 (60.0%) |
| Rata-rata Latensi / Struk | 2.09 detik | 19.26 detik |

*\*Catatan Baseline: Math Valid 100% terjadi karena Baseline hanya mengekstrak `total` tanpa memecah rincian item, sehingga aturan pengecekan baris/subtotal terlewati.*

### Analisis 3 Kasus Gagal Nyata
1. **`receipt_001`** (Asli: `60000`, Prediksi: `60000`, Status: `NEEDS_HUMAN_REVIEW`):
   - *Penyebab:* AI salah mengklasifikasikan `tax_mode='exclusive'` padahal harga barang sudah termasuk pajak (`inclusive`), sehingga Math Verifier menghitung `65455 != 60000`.
2. **`receipt_002`, `receipt_005`, `receipt_013`** (Asli: `91000`, `174600`, `120000`, Prediksi: `None`, Status: `REJECTED_BLUR`):
   - *Penyebab (False Rejection):* Ambang `blur_threshold = 60.0` pada Laplacian variance terlalu tinggi untuk foto struk asli beresolusi rendah atau tinta pudar (skor `18.6`, `34.6`, `46.8`).
3. **`receipt_010`** (Asli: `None`, Prediksi: `36000`, Status: `VERIFIED`):
   - *Penyebab (Label Kosong):* Data `total_price` pada `labels.jsonl` CORD untuk struk ini kosong (`None`), sehingga dianggap gagal Exact Match meski AI dan Math Verifier sebenarnya berhasil memverifikasi total `36000`.