#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""期末專題簡報用統計：直接從 production Neon 查詢 real 階段事件與回饋，寫出 build/final_stats.json。"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.utils import timezone  # noqa: E402

from railway.models import Feedback, UIEvent  # noqa: E402


def pct(part, total):
    return round(part * 100.0 / total, 1) if total else 0.0


def main():
    real = UIEvent.objects.filter(test_phase="real")
    events_total = real.count()
    sessions_total = real.values("session_id").distinct().count()
    first = real.order_by("occurred_at").values_list("occurred_at", flat=True).first()
    last = real.order_by("-occurred_at").values_list("occurred_at", flat=True).first()
    fmt = lambda d: timezone.localtime(d).strftime("%Y/%m/%d %H:%M") if d else ""
    search_rows = real.filter(event_type="search")
    search_total = search_rows.count()
    search_zero = sum(1 for row in search_rows.only("data") if int((row.data or {}).get("result_count", 0) or 0) == 0)
    filter_rows = real.filter(event_type="filter_change", page_id="results")
    filter_total = 0
    filter_zero = 0
    for row in filter_rows.only("data"):
        data = row.data or {}
        try:
            rc = int(str(data.get("result_count", "")))
        except (TypeError, ValueError):
            continue
        filter_total += 1
        if rc == 0:
            filter_zero += 1
    invalid_total = real.filter(event_type="form_invalid").count()
    invalid_terms = real.filter(
        event_type="form_invalid", target_id="form_ticket_form_post", data__field="terms"
    ).count()
    fb = Feedback.objects.all()
    stats = {
        "generated_at": timezone.localtime().strftime("%Y-%m-%d %H:%M"),
        "source": "Neon production / 本機 Django ORM",
        "kpi": {
            "events_total": events_total,
            "sessions_total": sessions_total,
            "range_start": fmt(first),
            "range_end": fmt(last),
        },
        "feedback": {
            "total": fb.count(),
            "likes": fb.filter(rating="like").count(),
            "dislikes": fb.filter(rating="dislike").count(),
        },
        "search_total": search_total,
        "search_zero": search_zero,
        "search_zero_pct": pct(search_zero, search_total),
        "filter_total": filter_total,
        "filter_zero": filter_zero,
        "filter_zero_pct": pct(filter_zero, filter_total),
        "invalid_total": invalid_total,
        "invalid_terms": invalid_terms,
    }
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), version()")
        database, version = cursor.fetchone()
    stats["database"] = database
    stats["postgres"] = version.split(" on ")[0]
    out = ROOT / "build" / "final_stats.json"
    out.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
