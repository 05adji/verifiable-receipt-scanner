import json
import time
from pathlib import Path
from eval.metrics import (
    get_ground_truth_total,
    is_arithmetically_consistent,
    is_exact_total_match,
)
from src.extractors.baseline_regex import extract_with_baseline
from src.pipeline import process_receipt

LABELS_PATH = Path("data/golden_set/labels.jsonl")
CORRUPTED_DIR = Path("data/golden_set/corrupted")


def run_baseline(records: list[dict]) -> dict:
    exact, valid, total_time = 0, 0, 0.0
    for rec in records:
        t0 = time.perf_counter()
        pred = extract_with_baseline(rec["image_path"])
        total_time += time.perf_counter() - t0
        if is_exact_total_match(pred, get_ground_truth_total(rec)):
            exact += 1
        if is_arithmetically_consistent(pred):
            valid += 1
    n = len(records)
    return {"exact": exact, "valid": valid, "latency": total_time / n, "n": n}


def run_ai_pipeline(records: list[dict]) -> tuple[dict, list[dict]]:
    exact, valid, total_time, false_rejects = 0, 0, 0.0, 0
    failures: list[dict] = []

    for idx, rec in enumerate(records, start=1):
        print(f"[{idx}/{len(records)}] Memproses {rec['id']}...", flush=True)
        t0 = time.perf_counter()
        out = process_receipt(rec["image_path"], use_cache=True)
        total_time += time.perf_counter() - t0

        gt_total = get_ground_truth_total(rec)
        if out.status == "REJECTED_BLUR":
            false_rejects += 1

        is_match = is_exact_total_match(out.receipt, gt_total)
        is_valid = out.status == "VERIFIED"
        if is_match:
            exact += 1
        if is_valid:
            valid += 1

        if not is_match or not is_valid:
            failures.append({
                "id": rec["id"],
                "gt_total": gt_total,
                "pred_total": out.receipt.total if out.receipt else None,
                "status": out.status,
                "retried": out.retried,
                "reason": out.message,
            })

        # Jeda singkat hanya jika memanggil API baru (bukan dari cache) agar aman dari limit 429
        if not out.from_cache:
            time.sleep(1.5)

    n = len(records)
    summary = {
        "exact": exact,
        "valid": valid,
        "false_rejects": false_rejects,
        "latency": total_time / n,
        "n": n,
    }
    return summary, failures


def run_blur_test() -> tuple[int, int]:
    corrupted_files = sorted(CORRUPTED_DIR.glob("*.jpg"))
    rejected = 0
    for img_path in corrupted_files:
        out = process_receipt(img_path, use_cache=True)
        if out.status == "REJECTED_BLUR":
            rejected += 1
    return rejected, len(corrupted_files)


def main():
    records = [
        json.loads(line)
        for line in LABELS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    print("=== 1. Menguji Baseline (RapidOCR + Regex) ===")
    base = run_baseline(records)

    print("\n=== 2. Menguji Sistem AI + Math Verifier ===")
    ai, failures = run_ai_pipeline(records)

    print("\n=== 3. Menguji Foto Rusak/Buram (Abstention Test) ===")
    true_blur_rejects, total_corrupted = run_blur_test()
    total_all_rejects = true_blur_rejects + ai["false_rejects"]
    abstention_precision = (
        true_blur_rejects / total_all_rejects if total_all_rejects > 0 else 0.0
    )

    n = base["n"]
    print("\n================ HASIL BENCHMARK ================")
    print(f"Baseline  -> Exact Match: {base['exact']}/{n} ({base['exact']/n:.1%}) | "
          f"Math Valid: {base['valid']}/{n} ({base['valid']/n:.1%}) | Latensi: {base['latency']:.2f}s")
    print(f"AI+Verify -> Exact Match: {ai['exact']}/{n} ({ai['exact']/n:.1%}) | "
          f"Math Valid: {ai['valid']}/{n} ({ai['valid']/n:.1%}) | Latensi: {ai['latency']:.2f}s")
    print(f"Foto Buram Ditolak : {true_blur_rejects}/{total_corrupted}")
    print(f"Abstention Precision: {true_blur_rejects}/{total_all_rejects} ({abstention_precision:.1%})")

    print("\n=== CONTOH KASUS GAGAL / PERLU CEK MANUAL ===")
    for f in failures[:5]:
        print(f"- {f['id']} | Asli={f['gt_total']} | Pred={f['pred_total']} | "
              f"Status={f['status']} | Retry={f['retried']} | Alasan: {f['reason']}")


if __name__ == "__main__":
    main()