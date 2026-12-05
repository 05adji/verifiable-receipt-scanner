import os
import tempfile
from pathlib import Path
import streamlit as st
from src.pipeline import process_receipt

st.set_page_config(page_title="Pemindai Struk Anti-Salah Hitung", page_icon="🧾", layout="wide")

st.title("🧾 Pemindai Struk Belanja Anti-Salah Hitung")
st.caption("Unggah foto struk belanja Indonesia—AI membaca barangnya, Python mengecek ulang hitungannya.")


def fmt_rp(amount: int | None) -> str:
    if amount is None:
        return "-"
    return f"Rp {amount:,}".replace(",", ".")


uploaded = st.file_uploader("Pilih foto struk (JPG, PNG, WEBP)", type=["jpg", "jpeg", "png", "webp"])

if uploaded is not None:
    col_img, col_res = st.columns([1, 1.3])
    with col_img:
        st.image(uploaded, caption="Foto Struk Diunggah", use_container_width=True)

    suffix = Path(uploaded.name).suffix or ".jpg"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(uploaded.getvalue())
        tmp.close()
        with st.spinner("Memeriksa ketajaman foto, membaca struk, & mengecek matematika..."):
            out = process_receipt(tmp.name)
    finally:
        if os.path.exists(tmp.name):
            os.remove(tmp.name)

    with col_res:
        if out.status == "VERIFIED":
            st.success("✅ **VERIFIED** — Semua hitungan matematika cocok!")
        elif out.status == "NEEDS_HUMAN_REVIEW":
            st.warning(f"⚠️ **PERLU CEK MANUAL** — {out.message}")
        else:
            st.error(f"🚫 **FOTO DITOLAK (BURAM)** — {out.message}")

        st.caption(f"Skor ketajaman: {out.blur_score} | Dari Cache: {'Ya' if out.from_cache else 'Tidak'} | Retry AI: {'Ya' if out.retried else 'Tidak'}")

        if out.receipt:
            r = out.receipt
            if r.merchant:
                st.subheader(f"🏪 {r.merchant}")

            if r.items:
                rows = [
                    {
                        "Nama Barang": it.name,
                        "Qty": it.qty,
                        "Harga Satuan": fmt_rp(it.unit_price),
                        "Total Baris": fmt_rp(it.line_total),
                    }
                    for it in r.items
                ]
                st.dataframe(rows, use_container_width=True, hide_index=True)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Subtotal", fmt_rp(r.subtotal))
            m2.metric(f"Pajak ({r.tax_mode})", fmt_rp(r.tax))
            m3.metric("Pembulatan", fmt_rp(r.rounding))
            m4.metric("Grand Total", fmt_rp(r.total))