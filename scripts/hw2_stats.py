#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""WS-5 統計匯出：讀 Neon production 的 UIEvent／Feedback，產出 build/hw2_stats.json。

用途：簡報產生器 build/report_hw2.py 的唯一數字來源（docs/HW2_REPORT_PLAN.md §3）。
口徑：docs/HW2_EVENT_CONTRACT.md §2–§4、§7；聚合邏輯全部委派 railway.analytics，
      本檔只負責挑欄位、補 meta（phase 分布／ui_version／資料區間／擷取時間）與 sql_notes。

用法（Windows，專案根目錄）：
    .venv\\Scripts\\python.exe scripts\\hw2_stats.py                 # 預設 --phase real
    .venv\\Scripts\\python.exe scripts\\hw2_stats.py --phase all
    .venv\\Scripts\\python.exe scripts\\hw2_stats.py --phase dev --out build/hw2_stats_dev.json

設計原則：
1. 唯讀：只做 SELECT；不寫 DB、不改資料、不建測試資料。
2. 不捏造：空資料時所有結構仍合法（空 list／0／None），meta.notice 標「資料待 12/3–12/4 蒐集後重跑」。
3. 事件 ≠ 人：sessions_total 是 COUNT(DISTINCT session_id)，不是人數。
4. 缺資料不補 0：fig4_duration／fig5_feedback 只列有資料的頁面；fig2_event_types 依契約固定 9 種才補 0。
5. Feedback 沒有 test_phase：phase 只篩 UIEvent，回饋統計為全表（meta.limitations 會寫明）。
6. 不輸出 session_id／event_id（契約 §7），只輸出聚合值；文字回饋另存 feedback_texts 供附錄人工分類。
"""

import argparse
import json
import os
import sys
import traceback
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Windows 主控台可能是 cp950，先固定 UTF-8 避免中文摘要爆掉。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # pragma: no cover - 舊環境沒有 reconfigure
    pass

SOURCE_LABEL = "Neon production"
SCHEMA_VERSION = "hw2-stats-v1"
NOTICE_EMPTY = (
    "目前所選階段尚無事件資料（N=0）。本檔不補 0、不推論；"
    "資料待 12/3–12/4 蒐集後重跑 scripts/hw2_stats.py，再由 build/report_hw2.py 重新產生簡報。"
)
NOTICE_FEEDBACK_ONLY = (
    "事件為 0 筆但已有回饋資料；事件相關圖表維持空白（缺資料不補 0），回饋圖表照實呈現。"
)
PHASE_DIST_KEYS = ("real", "acceptance", "dev", "empty", "other")


def _jsonable(value):
    """把 date／datetime 轉成 ISO 字串，其他原樣。"""
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _range_payload(range_info):
    """railway.analytics.make_range() 的 dict → 純 JSON。"""
    return {
        "start": _jsonable(range_info.get("start")),
        "end": _jsonable(range_info.get("end")),
        "days": int(range_info.get("days") or 0),
        "label": range_info.get("label") or "無資料",
    }


def _phase_distribution():
    """全表（不篩 phase）的 test_phase 分布：real／acceptance／dev／空字串／其他＋總數。"""
    from django.db.models import Count

    from railway.models import UIEvent

    raw = {
        (row["test_phase"] or "empty"): row["count"]
        for row in UIEvent.objects.values("test_phase").annotate(count=Count("id"))
    }
    dist = {key: int(raw.get(key, 0)) for key in PHASE_DIST_KEYS}
    known = set(PHASE_DIST_KEYS)
    dist["other"] = int(sum(count for key, count in raw.items() if key not in known))
    dist["total"] = int(UIEvent.objects.count())
    return dist


def _ui_versions():
    """ui_version 分布（附空字串筆數），給 P8／附錄口徑用。"""
    from django.db.models import Count

    from railway.models import UIEvent

    rows = (
        UIEvent.objects.values("ui_version")
        .annotate(count=Count("id"))
        .order_by("-count", "ui_version")
    )
    return [
        {"ui_version": row["ui_version"] or "", "count": int(row["count"])}
        for row in rows
    ]


def _target_label(target_id):
    """target_id → 可讀標籤（契約 §4 命名規則；不確定就保留原名）。"""
    from railway import analytics

    tid = str(target_id or "").strip()
    if not tid:
        return "（未帶 target_id）"
    if tid.startswith("nav_"):
        return "導覽列 → " + analytics.page_label(tid[4:])
    if tid.startswith("card_"):
        return "首頁卡片 → " + analytics.page_label(tid[5:])
    if tid.startswith("btn_"):
        return "按鈕：" + tid[4:]
    if tid.startswith("chart_"):
        return "圖表：" + tid[6:]
    if tid.startswith("filter_"):
        return "篩選：" + tid[7:]
    if tid.startswith("search_"):
        return "搜尋框：" + analytics.page_label(tid[7:])
    return tid


def _nav_ranking(phase, top_n=8):
    """FIG-3（選配）：nav_click × target_id 前 N 名＋其他；頁面無此區塊時報告改表格。"""
    from django.db.models import Count

    from railway import analytics

    rows = list(
        analytics.event_queryset(phase)
        .filter(event_type="nav_click")
        .values("target_id")
        .annotate(count=Count("id"))
        .order_by("-count", "target_id")
    )
    total = sum(int(row["count"]) for row in rows)
    ranked = rows[:top_n]
    other = int(sum(int(row["count"]) for row in rows[top_n:]))
    return {
        "labels": [_target_label(row["target_id"]) for row in ranked],
        "values": [int(row["count"]) for row in ranked],
        "target_ids": [row["target_id"] or "" for row in ranked],
        "top_n": top_n,
        "other_count": other,
        "n": total,
        "unit": "事件數（nav_click）",
        "note": "只算 nav_click 且有 target_id 的事件；空白代表該站未帶 target_id（契約 §4 要求補）。",
    }


def _cross_tab(phase):
    """頁面 × 事件類型交叉表（P15 交叉解讀用；同一份 phase 篩選）。"""
    from django.db.models import Count

    from railway import analytics

    matrix = {}
    for row in analytics.event_queryset(phase).values("page_id", "event_type").annotate(
        count=Count("id")
    ):
        matrix.setdefault(row["page_id"], {})[row["event_type"]] = int(row["count"])
    pages = analytics.page_ranking(phase)["rows"]
    event_keys = [key for key, _label in analytics.EVENT_TYPE_ORDER]
    rows = []
    for page in pages:
        counts = matrix.get(page["page_id"], {})
        item = {
            "page_id": page["page_id"],
            "label": page["label"],
            "total": int(page["count"]),
        }
        for key in event_keys:
            item[key] = int(counts.get(key, 0))
        rows.append(item)
    return {
        "columns": event_keys,
        "column_labels": [label for _key, label in analytics.EVENT_TYPE_ORDER],
        "rows": rows,
        "n": sum(row["total"] for row in rows),
        "note": "每列＝一個 page_id 的事件數；欄為 9 種 event_type；同一筆事件只落在一個欄。",
    }


def _feedback_texts(limit=120):
    """文字回饋（供附錄／P14 人工分類；不含任何可識別欄位）。"""
    from railway import analytics
    from railway.models import Feedback

    rows = Feedback.objects.order_by("-created_at", "-id")[:limit]
    result = []
    for row in rows:
        created = row.created_at
        result.append(
            {
                "created_at": _jsonable(created),
                "page_id": row.page_id,
                "page_label": analytics.page_label(row.page_id),
                "rating": row.rating,
                "rating_label": row.get_rating_display(),
                "comment": (row.comment or "").strip(),
                "coding": "待人工編碼",
            }
        )
    return {
        "rows": result,
        "limit": limit,
        "n": int(Feedback.objects.count()),
        "note": "文字分類由組員人工編碼（P14／T-1）；報表不自動判斷語氣，coder 欄位保留空白＝待人工。",
    }


def _sql_notes(phase):
    """附錄 C：每個數字對應的 ORM／SQL 口徑（不寫死表名，從 model meta 取）。"""
    from railway.models import Feedback, UIEvent

    events_table = UIEvent._meta.db_table
    feedback_table = Feedback._meta.db_table
    where = "" if phase == "all" else " WHERE test_phase = '%s'" % phase
    and_phase = "" if phase == "all" else " AND test_phase = '%s'" % phase

    notes = [
        {
            "key": "kpi.events_total",
            "label": "KPI-1 事件總筆數",
            "orm": "UIEvent.objects.filter(test_phase=<phase>).count()（--phase all 時不篩）",
            "sql": "SELECT COUNT(*) FROM %s%s;" % (events_table, where),
            "note": "一筆 event_id 一列；重送回報 duplicated，不新增列。",
        },
        {
            "key": "kpi.sessions_total",
            "label": "KPI-2 不同工作階段數",
            "orm": "UIEvent.objects.filter(...).aggregate(Count('session_id', distinct=True))",
            "sql": "SELECT COUNT(DISTINCT session_id) FROM %s%s;" % (events_table, where),
            "note": "工作階段 ≠ 人數；同一 session 可跨頁產生多筆事件。",
        },
        {
            "key": "kpi.likes_dislikes",
            "label": "KPI-3／KPI-4 讚與倒讚",
            "orm": "Feedback.objects.aggregate(Count('id', filter=Q(rating='like')), ...)",
            "sql": (
                "SELECT rating, COUNT(*) FROM %s GROUP BY rating;" % feedback_table
            ),
            "note": "Feedback 沒有 test_phase 欄位，phase 篩選不作用於回饋（全表）。",
        },
        {
            "key": "kpi.like_rate",
            "label": "整體按讚率（附分母）",
            "orm": "likes / feedback_total（denominator = like + dislike）",
            "sql": (
                "SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE rating='like') / NULLIF(COUNT(*),0), 1) "
                "FROM %s;" % feedback_table
            ),
            "note": "分母＝讚＋倒讚；分母 0 回 None（不是 0%）。",
        },
        {
            "key": "kpi.feedback_per_session",
            "label": "回饋率（回饋筆數÷工作階段數）",
            "orm": "feedback_total / sessions_total（本檔衍生比率）",
            "sql": "SELECT (SELECT COUNT(*) FROM %s)::numeric / NULLIF((SELECT COUNT(DISTINCT session_id) FROM %s%s),0);"
            % (feedback_table, events_table, where),
            "note": "衍生指標；分子為回饋全表、分母為所選 phase 的工作階段，口徑已揭露。",
        },
        {
            "key": "fig1_daily",
            "label": "FIG-1 每日操作趨勢",
            "orm": "annotate(day=TruncDate('occurred_at')).values('day').annotate(Count('id'))",
            "sql": (
                "SELECT (occurred_at AT TIME ZONE 'Asia/Taipei')::date AS day, COUNT(*) "
                "FROM %s%s GROUP BY 1 ORDER BY 1;" % (events_table, where)
            ),
            "note": "只列有事件的日期，不補 0；時區 Asia/Taipei。",
        },
        {
            "key": "fig2_event_types",
            "label": "FIG-2 事件類型排行（9 種固定順序）",
            "orm": "values('event_type').annotate(Count('id'))，缺的補 0",
            "sql": "SELECT event_type, COUNT(*) FROM %s%s GROUP BY event_type;" % (events_table, where),
            "note": "順序凍結為契約 §2 的 9 種；總和＝KPI-1。",
        },
        {
            "key": "fig3_pages",
            "label": "FIG-4 各頁面操作次數（報告 P12）",
            "orm": "values('page_id').annotate(Count('id'))，頁名由 PAGE_LABELS 轉中文",
            "sql": "SELECT page_id, COUNT(*) FROM %s%s GROUP BY page_id ORDER BY 2 DESC;" % (events_table, where),
            "note": "事件數不是瀏覽次數；page_id 未列白名單者顯示「未識別頁面（<id>）」。",
        },
        {
            "key": "fig3_nav_targets",
            "label": "FIG-3（選配）入口與導覽排行",
            "orm": "filter(event_type='nav_click').values('target_id').annotate(Count('id'))[:8]",
            "sql": (
                "SELECT target_id, COUNT(*) FROM %s WHERE event_type='nav_click'%s "
                "GROUP BY target_id ORDER BY 2 DESC LIMIT 8;" % (events_table, and_phase)
            ),
            "note": "只算 nav_click；第 9 名以後合併為「其他」。",
        },
        {
            "key": "fig4_duration",
            "label": "FIG-5 各頁面平均可見時間",
            "orm": "filter(event_type='page_duration')，逐筆 parse data.visible_ms 後平均÷1000",
            "sql": (
                "SELECT page_id, AVG(((data->>'visible_ms')::numeric)/1000.0) "
                "FROM %s WHERE event_type='page_duration'%s "
                "AND (data->>'visible_ms') ~ '^[0-9]+$' AND (data->>'visible_ms')::int > 0 "
                "GROUP BY page_id;" % (events_table, and_phase)
            ),
            "note": "只算可轉正整數的 visible_ms；無效值略過、不補 0；有效 n 逐頁標示。",
        },
        {
            "key": "fig5_feedback",
            "label": "FIG-6 各頁面回饋比較",
            "orm": "Feedback.objects.values('page_id','rating').annotate(Count('id'))",
            "sql": "SELECT page_id, rating, COUNT(*) FROM %s GROUP BY page_id, rating;" % feedback_table,
            "note": "分母＝該頁 like + dislike；phase 不作用（Feedback 無 test_phase）。",
        },
        {
            "key": "cross_tab",
            "label": "頁面 × 事件類型交叉表（P15）",
            "orm": "values('page_id','event_type').annotate(Count('id'))",
            "sql": (
                "SELECT page_id, event_type, COUNT(*) FROM %s%s "
                "GROUP BY page_id, event_type;" % (events_table, where)
            ),
            "note": "同一筆事件只落在一個 event_type 欄，列總和＝fig3_pages。",
        },
        {
            "key": "meta.phase_distribution",
            "label": "test_phase 分布（不被 --phase 篩選影響）",
            "orm": "UIEvent.objects.values('test_phase').annotate(Count('id'))",
            "sql": "SELECT COALESCE(NULLIF(test_phase,''),'empty'), COUNT(*) FROM %s GROUP BY 1;" % events_table,
            "note": "空字串代表未標記階段的列；total 為全表筆數。",
        },
    ]
    return notes


def build_stats(phase="real"):
    """組出完整 hw2_stats.json 內容（純 JSON 可序列化）。"""
    from django.utils import timezone

    from railway import analytics

    now = timezone.localtime()
    report = analytics.build_report(phase)
    kpis = report["kpis"]

    phase_distribution = _phase_distribution()
    ui_versions = _ui_versions()
    event_range = _range_payload(report["event_range"])
    feedback_range = _range_payload(report["feedback_range"])

    events_total = int(kpis["events_total"])
    sessions_total = int(kpis["sessions_total"])
    feedback_total = int(kpis["feedback_total"])
    likes = int(kpis["likes"])
    dislikes = int(kpis["dislikes"])
    like_rate = kpis["like_rate"]
    duration_rows = report["durations"]["rows"]
    valid_duration_n = int(report["durations"]["valid_n"])

    feedback_per_session = None
    if sessions_total:
        feedback_per_session = round(float(feedback_total) * 100.0 / float(sessions_total), 1)

    summary_by_key = {item["key"]: item for item in report["summary"]}
    top_page = next((row for row in report["pages"]["rows"] if row["count"] > 0), None)
    longest = next((row for row in duration_rows if row["n"] > 0), None)

    empty_events = events_total == 0
    empty_feedback = feedback_total == 0
    notice = None
    if empty_events and empty_feedback:
        notice = NOTICE_EMPTY
    elif empty_events:
        notice = NOTICE_FEEDBACK_ONLY

    stats = {
        "schema_version": SCHEMA_VERSION,
        "meta": {
            "generated_at": now.isoformat(timespec="seconds"),
            "generated_at_label": now.strftime("%Y-%m-%d %H:%M:%S") + "（Asia/Taipei）",
            "captured_date": now.strftime("%Y-%m-%d"),
            "source": SOURCE_LABEL,
            "source_detail": {
                "orm": "Django ORM（railway.analytics.build_report）",
                "settings": "config.settings",
                "database_alias": "default",
                "database_engine": "django.db.backends.postgresql",
                "read_only": True,
            },
            "phase": report["phase"],
            "phase_label": report["phase_label"],
            "phase_filter_applied": report["phase"] != "all",
            "phase_distribution": phase_distribution,
            "phase_distribution_note": (
                "phase 分布為全表統計，不受 --phase 影響；real／acceptance／dev／empty（未標記）／other。"
            ),
            "ui_version": ui_versions,
            "date_range": event_range,
            "feedback_range": feedback_range,
            "totals": {
                "events": events_total,
                "feedback": feedback_total,
                "valid_page_duration": valid_duration_n,
            },
            "empty": empty_events,
            "empty_events": empty_events,
            "empty_feedback": empty_feedback,
            "notice": notice,
            "limitations": report["limitations"],
            "trace": {
                "event_contract": "docs/HW2_EVENT_CONTRACT.md（v1.1）",
                "report_plan": "docs/HW2_REPORT_PLAN.md（v1）",
                "analytics_page": "/analytics/（公開唯讀 KPI 與 5 圖，同一口徑）",
                "report_generator": "build/report_hw2.py 只讀本檔、不重算數字",
            },
        },
        "kpi": {
            "events_total": events_total,
            "sessions_total": sessions_total,
            "likes": likes,
            "dislikes": dislikes,
            "feedback_total": feedback_total,
            "like_rate": like_rate,
            "like_rate_denominator": feedback_total,
            "like_rate_label": (
                "—" if like_rate is None else "%.1f%%（%d 讚／%d 筆回饋）" % (like_rate, likes, feedback_total)
            ),
            "feedback_per_session": feedback_per_session,
            "feedback_per_session_note": "回饋筆數÷工作階段數（衍生指標，分母為所選 phase 的 sessions_total）。",
            "valid_page_duration_n": valid_duration_n,
            "event_not_person": "事件數 ≠ 人數；sessions_total 是工作階段數。",
            "unit": {"events_total": "筆", "sessions_total": "個工作階段", "likes": "筆", "dislikes": "筆"},
        },
        "fig1_daily": {
            "labels": [row["label"] for row in report["daily"]["rows"]],
            "values": [int(row["count"]) for row in report["daily"]["rows"]],
            "dates": [row["date"] for row in report["daily"]["rows"]],
            "n": int(report["daily"]["n"]),
            "day_count": int(report["daily"]["day_count"]),
            "unit": "事件數",
            "note": "依 occurred_at 的台北日期分組；只列有事件的日期，缺日不補 0。",
        },
        "fig2_event_types": {
            "labels": [row["label"] for row in report["event_types"]["rows"]],
            "values": [int(row["count"]) for row in report["event_types"]["rows"]],
            "keys": [row["event_type"] for row in report["event_types"]["rows"]],
            "n": int(report["event_types"]["n"]),
            "unit": "事件數",
            "note": "固定 9 種順序（契約 §2），缺的補 0；總和＝KPI-1。不可解讀為人數。",
        },
        "fig3_pages": {
            "labels": [row["label"] for row in report["pages"]["rows"]],
            "values": [int(row["count"]) for row in report["pages"]["rows"]],
            "page_ids": [row["page_id"] for row in report["pages"]["rows"]],
            "n": int(report["pages"]["n"]),
            "page_count": int(report["pages"]["page_count"]),
            "unit": "事件數",
            "note": "group by page_id；事件數不是瀏覽次數。",
        },
        "fig4_duration": {
            "labels": [row["label"] for row in duration_rows],
            "values": [float(row["avg_seconds"]) for row in duration_rows],
            "n": [int(row["n"]) for row in duration_rows],
            "page_ids": [row["page_id"] for row in duration_rows],
            "total_ms": [int(row["total_ms"]) for row in duration_rows],
            "valid_n": valid_duration_n,
            "page_count": int(report["durations"]["page_count"]),
            "unit": "秒",
            "note": "只算 page_duration 且 data.visible_ms 可轉正整數的筆數；缺資料不補 0；平均＝總毫秒÷有效 n。",
        },
        "fig5_feedback": {
            "labels": [row["label"] for row in report["feedback"]["rows"]],
            "like": [int(row["like"]) for row in report["feedback"]["rows"]],
            "dislike": [int(row["dislike"]) for row in report["feedback"]["rows"]],
            "total": [int(row["total"]) for row in report["feedback"]["rows"]],
            "like_rate": [row["like_rate"] for row in report["feedback"]["rows"]],
            "page_ids": [row["page_id"] for row in report["feedback"]["rows"]],
            "n": int(report["feedback"]["n"]),
            "page_count": int(report["feedback"]["page_count"]),
            "phase_applied": False,
            "unit": "回饋筆數",
            "note": "Feedback 沒有 test_phase：phase 不作用，為全表統計；分母＝該頁 like+dislike。",
        },
        "fig3_nav_targets": _nav_ranking(report["phase"]),
        "rules_summary": {
            "top_page": {
                **summary_by_key.get("top_page", {}),
                "page_id": top_page["page_id"] if top_page else None,
                "label_value": top_page["label"] if top_page else None,
                "count": int(top_page["count"]) if top_page else 0,
                "share_pct": (
                    round(top_page["count"] * 100.0 / events_total, 1)
                    if top_page and events_total
                    else None
                ),
                "n": events_total,
            },
            "longest_duration": {
                **summary_by_key.get("longest_duration", {}),
                "page_id": longest["page_id"] if longest else None,
                "label_value": longest["label"] if longest else None,
                "avg_seconds": float(longest["avg_seconds"]) if longest else None,
                "n": int(longest["n"]) if longest else 0,
            },
            "like_rate": {
                **summary_by_key.get("like_rate", {}),
                "likes": likes,
                "dislikes": dislikes,
                "denominator": feedback_total,
                "rate": like_rate,
            },
            "texts": [item["text"] for item in report["summary"]],
            "insufficient_sample": any(item.get("insufficient") for item in report["summary"]),
            "note": "規則式摘要只描述本次樣本，樣本 n<3 不排名優劣。",
        },
        "cross_tab": _cross_tab(report["phase"]),
        "feedback_texts": _feedback_texts(),
        "sql_notes": _sql_notes(report["phase"]),
    }
    return stats


def write_json(stats, out_path):
    out = Path(out_path)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(stats, ensure_ascii=False, indent=2, default=_jsonable) + "\n"
    out.write_text(payload, encoding="utf-8")
    return out


def print_summary(stats, out_path):
    meta = stats["meta"]
    kpi = stats["kpi"]
    print("=" * 72)
    print("HW2 統計匯出｜phase=%s（%s）" % (meta["phase"], meta["phase_label"]))
    print("來源：%s｜擷取：%s" % (meta["source"], meta["generated_at_label"]))
    print("-" * 72)
    print("KPI-1 事件總筆數      : %d 筆" % kpi["events_total"])
    print("KPI-2 不同工作階段數  : %d 個（≠人數）" % kpi["sessions_total"])
    print("KPI-3 讚              : %d 筆" % kpi["likes"])
    print("KPI-4 倒讚            : %d 筆" % kpi["dislikes"])
    print("按讚率                : %s（分母 %d）" % (
        "—" if kpi["like_rate"] is None else "%.1f%%" % kpi["like_rate"],
        kpi["like_rate_denominator"],
    ))
    print("-" * 72)
    print("資料區間              : %s" % meta["date_range"]["label"])
    print("回饋區間              : %s" % meta["feedback_range"]["label"])
    print("phase 分布（全表）    : real=%d acceptance=%d dev=%d empty=%d other=%d｜total=%d" % (
        meta["phase_distribution"]["real"],
        meta["phase_distribution"]["acceptance"],
        meta["phase_distribution"]["dev"],
        meta["phase_distribution"]["empty"],
        meta["phase_distribution"]["other"],
        meta["phase_distribution"]["total"],
    ))
    print("圖表：day=%d｜event_type=%d｜page=%d｜duration 有效 n=%d｜feedback 頁=%d" % (
        stats["fig1_daily"]["day_count"],
        stats["fig2_event_types"]["n"],
        stats["fig3_pages"]["page_count"],
        stats["fig4_duration"]["valid_n"],
        stats["fig5_feedback"]["page_count"],
    ))
    print("規則摘要：")
    for text in stats["rules_summary"]["texts"]:
        print("  - %s" % text)
    if meta["notice"]:
        print("-" * 72)
        print("注意：%s" % meta["notice"])
    print("-" * 72)
    print("輸出：%s" % out_path)
    print("=" * 72)


def main(argv=None):
    parser = argparse.ArgumentParser(description="HW2 統計匯出（唯讀 Neon → build/hw2_stats.json）")
    parser.add_argument("--phase", choices=list(PHASE_CHOICES), default="real", help="事件階段篩選（預設 real）")
    parser.add_argument("--out", default="build/hw2_stats.json", help="輸出 JSON 路徑（預設 build/hw2_stats.json）")
    parser.add_argument("--quiet", action="store_true", help="只輸出錯誤訊息")
    args = parser.parse_args(argv)

    import django

    django.setup()

    try:
        stats = build_stats(args.phase)
        out = write_json(stats, args.out)
    except Exception as exc:  # DB 連線或查詢失敗：明確報錯，不產出半套檔案
        print("統計匯出失敗：%s" % exc, file=sys.stderr)
        traceback.print_exc()
        return 1

    if not args.quiet:
        print_summary(stats, out)
    return 0


PHASE_CHOICES = ("real", "acceptance", "dev", "all")

if __name__ == "__main__":
    sys.exit(main())
