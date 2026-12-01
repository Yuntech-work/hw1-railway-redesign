"""HW2 統計視覺化視圖。

GET /analytics/（url name = railway:analytics）：
1. 公開唯讀聚合區：KPI＋5 張圖＋規則式摘要。不得出現任何意見原文、
   session_id、event_id（docs/HW2_EVENT_CONTRACT.md §7.2–7.3）。
2. staff 完整區（request.user.is_staff）：額外顯示最新 100 筆回饋意見列表。
3. 匯出：同一個 view 用 query string 區分，不新增路由。
   - ?export=csv  → UTF-8 BOM CSV（Excel 不亂碼）
   - ?export=json → JSON（含 KPI 與聚合結果，供報告追溯）
   只有 staff 能用；匿名（含已登入非 staff）一律 403。
"""

import csv
import io

from django.http import (
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from . import analytics

FEEDBACK_LIST_LIMIT = 100
EXPORT_FORMATS = ("csv", "json")


def _forbidden(message="僅 staff 可匯出回饋資料。"):
    return HttpResponseForbidden(message, content_type="text/plain; charset=utf-8")


def _bad_request(message):
    return HttpResponseBadRequest(message, content_type="text/plain; charset=utf-8")


def _export_rows():
    """匯出用：全部回饋（不截 100 筆），時間轉成本地時間字串。"""
    rows = []
    for row in analytics.feedback_queryset().order_by("-created_at", "-id"):
        created_at = timezone.localtime(row.created_at)
        rows.append(
            {
                "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "page_id": row.page_id,
                "page_label": analytics.page_label(row.page_id),
                "rating": row.rating,
                "rating_label": row.get_rating_display(),
                "comment": row.comment or "",
            }
        )
    return rows


def _export_csv(phase):
    rows = _export_rows()
    buffer = io.StringIO()
    # utf-8-sig：Excel 讀 CSV 不會把中文變亂碼（BOM 由 HttpResponse 編碼時寫出）
    buffer.write("\ufeff")
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(["created_at", "page_id", "page_label", "rating", "rating_label", "comment"])
    for row in rows:
        writer.writerow(
            [
                row["created_at"],
                row["page_id"],
                row["page_label"],
                row["rating"],
                row["rating_label"],
                row["comment"],
            ]
        )
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    filename = f"hw2_feedback_{timezone.localdate():%Y%m%d}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response


def _export_json(phase):
    report = analytics.build_report(phase)
    rows = _export_rows()
    payload = {
        "exported_at": timezone.localtime().strftime("%Y-%m-%d %H:%M:%S"),
        "source": "Neon production / /analytics/",
        "phase": phase,
        "phase_label": analytics.phase_label(phase),
        "notes": [
            analytics.LIMITATION_EVENT_NOT_PERSON,
            analytics.LIMITATION_NO_ZERO_FILL,
            analytics.LIMITATION_FEEDBACK_NO_PHASE,
        ],
        "kpi": report["kpis"],
        "event_range": {
            "start": report["event_range"]["start"].isoformat() if report["event_range"]["start"] else None,
            "end": report["event_range"]["end"].isoformat() if report["event_range"]["end"] else None,
            "days": report["event_range"]["days"],
        },
        "daily": report["daily"]["rows"],
        "event_types": report["event_types"]["rows"],
        "pages": report["pages"]["rows"],
        "durations": report["durations"]["rows"],
        "feedback_by_page": report["feedback"]["rows"],
        "feedback": rows,
    }
    response = JsonResponse(payload, json_dumps_params={"ensure_ascii": False, "indent": 2})
    filename = f"hw2_stats_{timezone.localdate():%Y%m%d}.json"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "no-store"
    return response


@require_GET
def analytics_page(request):
    """GET /analytics/（含 ?phase=real|acceptance|dev|all 與 ?export=csv|json）。"""
    phase = analytics.normalize_phase(request.GET.get("phase"))
    export = (request.GET.get("export") or "").strip().lower()

    if export:
        # 契約 §7.2：匯出只給 staff；匿名或一般會員 403。
        if not request.user.is_staff:
            return _forbidden()
        if export == "csv":
            return _export_csv(phase)
        if export == "json":
            return _export_json(phase)
        return _bad_request(f"不支援的匯出格式：{export}（可用：csv、json）")

    report = analytics.build_report(phase)
    context = {
        "page_title": "行為統計分析",
        "phase": phase,
        "phase_label": analytics.phase_label(phase),
        "phase_filters": [
            {"value": value, "label": label, "active": value == phase}
            for value, label in analytics.PHASE_FILTERS
        ],
        "report": report,
        "chart_data": analytics.chart_payload(report),
        "limitations": report["limitations"],
        "is_staff_viewer": bool(request.user.is_staff),
    }
    if request.user.is_staff:
        # 意見原文只在 staff 分支查詢；匿名 response 完全不含這些資料。
        context["feedback_rows"] = analytics.feedback_rows_for_staff(FEEDBACK_LIST_LIMIT)
        context["feedback_list_limit"] = FEEDBACK_LIST_LIMIT
    response = render(request, "railway/analytics.html", context)
    response["Cache-Control"] = "no-store"
    return response
