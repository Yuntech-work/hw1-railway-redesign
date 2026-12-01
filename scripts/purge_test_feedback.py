"""清除測試期產生的回饋（12/4 資料凍結前用）。

只刪除 comment 以 "E2E：" 或 "驗收：" 開頭（agent／正式驗收腳本留下的樣本），
不會動到真實訪客回饋。預設 dry-run，加 --yes 才真的刪。

用法：.venv\\Scripts\\python.exe scripts\\purge_test_feedback.py [--yes]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from railway.models import Feedback  # noqa: E402

PREFIXES = ("E2E：", "E2E:", "驗收：", "驗收:")
rows = Feedback.objects.filter(comment__regex=r"^(E2E|驗收)[:：]")
print(f"符合測試標記的回饋：{rows.count()} 筆（總回饋 {Feedback.objects.count()} 筆）")
for row in rows.order_by("id"):
    print(f"  #{row.id} {row.created_at:%Y-%m-%d %H:%M} {row.page_id} {row.rating} {row.comment[:30]}")
if "--yes" in sys.argv:
    deleted, _ = rows.delete()
    print(f"已刪除 {deleted} 筆")
else:
    print("（dry-run；加 --yes 才會真的刪除）")
