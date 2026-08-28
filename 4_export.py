# 4_export.py - xuat 2 file Excel: 5000 dong + 1000 dong
# Chay: python -X utf8 4_export.py
import random, sys, os
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

NHOM = "X"        # <<< DOI THANH SO NHOM
MODE = "A"        # "A" = ban 1k la tap con cua 5k | "B" = 2 bo doc lap (can >=6000 cau)
IN_FILE = "data/clean/sentences.txt"
SEED = 42         # co dinh de chay lai ra ket qua y het

clean = [l.strip() for l in open(IN_FILE, encoding="utf-8") if l.strip()]
print(f"Cau sach doc duoc: {len(clean)}")


def export(lines, path):
    df = pd.DataFrame({"stt": range(1, len(lines) + 1), "nội dung câu văn": lines})
    dup = df["nội dung câu văn"].duplicated().sum()
    assert dup == 0, f"Con {dup} dong trung lap!"
    assert df["nội dung câu văn"].str.len().max() < 32000, "Co o vuot gioi han Excel!"
    assert df["nội dung câu văn"].str.strip().ne("").all(), "Co o rong!"
    df.to_excel(path, index=False, sheet_name="data")
    print(f"  v {path}  ->  {len(df)} dong")


if MODE == "A":
    if len(clean) < 5000:
        raise SystemExit(f"!! Thieu {5000 - len(clean)} cau. Crawl them roi chay lai 3_clean.py")
    big = clean[:5000]
    random.seed(SEED)
    small = random.sample(big, 1000)
else:
    if len(clean) < 6000:
        raise SystemExit(f"!! Thieu {6000 - len(clean)} cau cho che do B (can 6000).")
    big, small = clean[:5000], clean[5000:6000]

os.makedirs("data", exist_ok=True)
export(big,   f"data/BaiTap1_Nhom{NHOM}_5000dong.xlsx")
export(small, f"data/BaiTap1_Nhom{NHOM}_1000dong.xlsx")
print("\nXONG. Mo file bang Excel kiem tra tieng Viet truoc khi nop.")
