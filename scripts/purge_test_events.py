"""清除「測試期但被標成 real」的事件（資料凍結前用）。

背景：Render 上用預設 test_phase=real，若組員在正式蒐集開始前先用瀏覽器測試，
這些操作會被記成 real。本工具以「時間窗」刪除該期間的 real 事件，
讓報告的 real 資料只包含正式蒐集期的真實訪客。預設 dry-run。

用法：
  .venv\\Scripts\\python.exe scripts\\purge_test_events.py --before 2026-12-03T00:00 --dry-run
  .venv\\Scripts\\python.exe scripts\\purge_test_events.py --before 2026-12-03T00:00 --yes
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.utils import timezone  # noqa: E402
from django.utils.dateparse import parse_datetime  # noqa: E402

from railway.models import UIEvent  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True, help="刪除此時間點之前的 real 事件（ISO8601，含時區；例 2026-12-03T00:00+08:00）")
    parser.add_argument("--yes", action="store_true", help="真的刪除（預設只列出）")
    args = parser.parse_args()

    cutoff = parse_datetime(args.before)
    if cutoff is None:
        print("--before 無法解析，請用 2026-12-03T00:00+08:00 這種格式")
        return 2
    if cutoff.tzinfo is None:
        cutoff = timezone.make_aware(cutoff)

    rows = UIEvent.objects.filter(test_phase="real", occurred_at__lt=cutoff).order_by("occurred_at")
    print(f"real 事件總數：{UIEvent.objects.filter(test_phase='real').count()}")
    print(f"符合條件（real 且 occurred_at < {cutoff.isoformat()}）：{rows.count()} 筆")
    for row in rows[:20]:
        print(f"  #{row.id} {row.occurred_at:%Y-%m-%d %H:%M} {row.page_id:12s} {row.event_type:14s} {row.target_id}")
    if rows.count() > 20:
        print(f"  …其餘 {rows.count() - 20} 筆省略")
    if args.yes:
        deleted, _ = rows.delete()
        print(f"已刪除 {deleted} 筆")
    else:
        print("（dry-run；確認無誤後加 --yes）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
