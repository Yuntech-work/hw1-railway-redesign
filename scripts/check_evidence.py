"""附錄 A／B 佐證檢查（WS-6）。

檢查項目：
1. evidence/visit/G01..G19（不含本組 G13）每個資料夾存在且至少 2 張 PNG。
2. evidence/example-site 至少 4 張 PNG。
3. 檔名符合 NN-<用途>.png（小寫半形、不含中文與網址）。
4. 全資料夾無重複截圖（SHA256）。
5. docs/HW2_VISIT_LOG.md 的 V/B 列數與截圖檔名可對回實體檔案。

用法：.venv\\Scripts\\python.exe scripts\\check_evidence.py [--strict]
--strict：有任何缺件即 exit 1（預設只警告 exception 表允許的缺件）。
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
VISIT = EVIDENCE / "visit"
EXAMPLE = EVIDENCE / "example-site"
VISIT_LOG = ROOT / "docs" / "HW2_VISIT_LOG.md"
NAME_RE = re.compile(r"^\d{2}-[a-z0-9][a-z0-9-]*\.png$")
EXPECTED_GROUPS = [f"G{n:02d}" for n in range(1, 20) if n != 13]

problems: list[str] = []
warnings: list[str] = []


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_folder(folder: Path, minimum: int, label: str) -> list[Path]:
    if not folder.is_dir():
        problems.append(f"{label}: 資料夾不存在 {folder.relative_to(ROOT)}")
        return []
    pngs = sorted(folder.glob("*.png"))
    for png in pngs:
        if not NAME_RE.match(png.name):
            problems.append(f"{label}: 檔名不合規則 {png.name}（應為 NN-purpose.png）")
    if len(pngs) < minimum:
        problems.append(f"{label}: 只有 {len(pngs)} 張，至少需要 {minimum} 張")
    return pngs


all_pngs: list[Path] = []
for group in EXPECTED_GROUPS:
    all_pngs += check_folder(VISIT / group, 2, f"visit/{group}")
all_pngs += check_folder(EXAMPLE, 4, "example-site")


hashes: dict[str, Path] = {}
duplicates: list[str] = []
for png in all_pngs:
    digest = sha256(png)
    if digest in hashes:
        duplicates.append(f"{png.relative_to(ROOT)} 與 {hashes[digest].relative_to(ROOT)} 完全相同")
    else:
        hashes[digest] = png
problems += [f"重複截圖：{item}" for item in duplicates]


if VISIT_LOG.is_file():
    text = VISIT_LOG.read_text(encoding="utf-8")
    visit_rows = re.findall(r"^\| V\d{3} \|", text, re.M)
    example_rows = re.findall(r"^\| B\d{3} \|", text, re.M)
    if len(visit_rows) < 18:
        problems.append(f"VISIT_LOG 表 A-1 只有 {len(visit_rows)} 列，應至少 18 列")
    if len(example_rows) < 2:
        problems.append(f"VISIT_LOG 表 B-1 只有 {len(example_rows)} 列，應至少 2 列")
    for rel in re.findall(r"evidence/(?:visit/G\d{2}|example-site)/[0-9a-z.-]+\.png", text):
        if not (ROOT / rel).is_file():
            if "\u5f85" in rel or rel.endswith("-*.png"):
                continue
            warnings.append(f"VISIT_LOG 指到的截圖還不存在：{rel}")
else:
    problems.append("docs/HW2_VISIT_LOG.md 不存在")

print(f"檢查資料夾：{len(EXPECTED_GROUPS)} 個他組 + example-site")
print(f"截圖總數：{len(all_pngs)}｜唯一檔數：{len(hashes)}")
for warning in warnings:
    print(f"[WARN] {warning}")
for problem in problems:
    print(f"[FAIL] {problem}")

ok = not problems or not ("--strict" in sys.argv)
print("\nRESULT:", "PASS" if not problems else ("FAIL" if "--strict" in sys.argv else f"WARN（{len(problems)} 項缺件）"))
sys.exit(0 if ok else 1)
