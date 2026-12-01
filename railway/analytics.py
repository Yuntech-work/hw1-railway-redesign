"""HW2 統計聚合（純 ORM、唯讀）。

口徑來源：
- docs/HW2_EVENT_CONTRACT.md §2–§4、§7（事件名稱、page_id 白名單、隱私界線）
- docs/HW2_REPORT_PLAN.md §3（KPI／FIG-1～FIG-5／規則式摘要）

設計原則（WS-4）：
1. 所有聚合都在這裡用 ORM 完成，view 不拼 SQL 字串。
2. 全部吃 `phase` 參數（real／acceptance／dev／all，預設 real；all 不篩）。
3. 「缺資料不補 0」：FIG-4（平均可見時間）與 FIG-5（回饋）只列有資料的頁面；
   FIG-2（事件類型）依契約固定 9 種順序，缺的才補 0。
4. 事件 ≠ 人：KPI-2 是 COUNT(DISTINCT session_id)（工作階段），不是人數。
5. 回饋表（Feedback）沒有 test_phase 欄位，phase 篩選只作用在 UIEvent；
   回饋統計一律全表，UI 與匯出都會標註這件事，避免口徑被誤讀。
6. 不輸出 session_id／event_id（公開唯讀區不得出現可識別欄位，契約 §7.3）。
"""

from django.db.models import Count, Max, Min, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import Feedback, UIEvent

# --------------------------------------------------------------------------- #
# 契約常數（不得自創名稱）
# --------------------------------------------------------------------------- #

PHASE_CHOICES = ("real", "acceptance", "dev", "all")
DEFAULT_PHASE = "real"
PHASE_LABELS = {
    "real": "真實資料（real）",
    "acceptance": "驗收資料（acceptance）",
    "dev": "開發資料（dev）",
    "all": "全部階段（all）",
}
# 只列可切換的階段；all 另外給「全部」chip
PHASE_FILTERS = (
    ("real", "真實資料"),
    ("acceptance", "驗收資料"),
    ("dev", "開發資料"),
    ("all", "全部"),
)

# 契約 §2 九種事件，順序凍結（FIG-2 依此順序、缺的補 0）
EVENT_TYPE_ORDER = (
    ("page_view", "頁面瀏覽"),
    ("nav_click", "導覽點擊"),
    ("button_click", "按鈕點擊"),
    ("search", "搜尋"),
    ("filter_change", "篩選變更"),
    ("chart_change", "圖表切換"),
    ("page_duration", "頁面停留"),
    ("form_invalid", "表單驗證失敗"),
    ("form_validated", "表單驗證通過"),
)
EVENT_TYPE_LABELS = dict(EVENT_TYPE_ORDER)

# 契約 §3 page_id 白名單（13 頁；login／signup 在契約同一列，這裡各自給標籤）
# 2026-12-01 Lead 契約變更：新增 analytics（/analytics/ 公開唯讀統計頁，chart_change 落點）
PAGE_LABELS = {
    "analytics": "行為統計",
    "home": "首頁",
    "search": "查詢表單",
    "results": "查詢結果／篩選",
    "compare": "班次比較",
    "fares": "票價與優惠",
    "carriage": "選車廂",
    "ticket": "選票種",
    "passenger": "乘客資料",
    "complete": "訂票完成",
    "status": "服務狀態",
    "my_bookings": "我的訂單",
    "profile": "會員資料",
    "login": "登入",
    "signup": "註冊",
    "unknown": "未識別頁面（unknown）",
}
UNKNOWN_PAGE_LABEL = "未識別頁面"

# 公開區固定文案（模板會再包一層說明）
LIMITATION_EVENT_NOT_PERSON = "事件數 ≠ 人數：同一工作階段（session）可產生多筆事件，KPI-2 是工作階段數。"
LIMITATION_NO_ZERO_FILL = "缺資料不補 0：平均可見時間與回饋只列有資料的頁面，沒有資料不代表 0。"
LIMITATION_FEEDBACK_NO_PHASE = "回饋表沒有 test_phase 欄位：phase 篩選只作用於事件，回饋統計為全表。"
LIMITATION_SMALL_SAMPLE = "樣本 n<3 時只描述現況、不排名優劣。"


# --------------------------------------------------------------------------- #
# 小工具
# --------------------------------------------------------------------------- #

def normalize_phase(value):
    """把 query string 的 phase 收斂到合法值；非法值回預設 real（不 500、不 400）。"""
    candidate = str(value or "").strip().lower()
    return candidate if candidate in PHASE_CHOICES else DEFAULT_PHASE


def phase_label(phase):
    return PHASE_LABELS.get(phase, PHASE_LABELS[DEFAULT_PHASE])


def page_label(page_id):
    """page_id → 中文頁名；未列入白名單的照契約回「未識別頁面」。"""
    pid = str(page_id or "").strip()
    if not pid:
        return UNKNOWN_PAGE_LABEL
    return PAGE_LABELS.get(pid, f"{UNKNOWN_PAGE_LABEL}（{pid}）")


def event_type_label(event_type):
    return EVENT_TYPE_LABELS.get(str(event_type or "").strip(), str(event_type or ""))


def parse_visible_ms(value):
    """把 data.visible_ms 轉成正整數毫秒；不可轉、布林、<=0 一律視為無效（回 None）。"""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        ms = int(value)
    elif isinstance(value, str):
        try:
            ms = int(value.strip())
        except (TypeError, ValueError):
            return None
    else:
        return None
    return ms if ms > 0 else None


def _rate(numerator, denominator):
    """百分比（一位小數）；分母 0 回 None（不是 0%）。"""
    if not denominator:
        return None
    return round(float(numerator) * 100.0 / float(denominator), 1)


def _local_date(value):
    if value is None:
        return None
    if timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.date()


def _format_rate(rate):
    return "—" if rate is None else f"{rate:.1f}%"


def _format_seconds(seconds):
    # N1：平均不足 0.05 秒時，一位小數會變成 0.0；改用 2 位小數（圖表同樣以 2 位小數輸出）
    return f"{seconds:.2f}"


# --------------------------------------------------------------------------- #
# 查詢基底
# --------------------------------------------------------------------------- #

def event_queryset(phase=DEFAULT_PHASE):
    """依 phase 篩 UIEvent；all 不篩。"""
    phase = normalize_phase(phase)
    qs = UIEvent.objects.all()
    if phase != "all":
        qs = qs.filter(test_phase=phase)
    return qs


def feedback_queryset():
    """回饋全表（Feedback 沒有 test_phase，phase 篩選不作用）。"""
    return Feedback.objects.all()


# --------------------------------------------------------------------------- #
# KPI
# --------------------------------------------------------------------------- #

def event_kpis(phase=DEFAULT_PHASE):
    agg = event_queryset(phase).aggregate(
        events_total=Count("id"),
        sessions_total=Count("session_id", distinct=True),
    )
    return {
        "events_total": agg["events_total"] or 0,
        "sessions_total": agg["sessions_total"] or 0,
    }


def feedback_kpis():
    agg = feedback_queryset().aggregate(
        feedback_total=Count("id"),
        likes=Count("id", filter=Q(rating="like")),
        dislikes=Count("id", filter=Q(rating="dislike")),
    )
    total = agg["feedback_total"] or 0
    likes = agg["likes"] or 0
    dislikes = agg["dislikes"] or 0
    return {
        "feedback_total": total,
        "likes": likes,
        "dislikes": dislikes,
        "like_rate": _rate(likes, total),
    }


def build_kpis(phase=DEFAULT_PHASE):
    """四項 KPI：事件總筆數、不同工作階段數、讚數、倒讚數（+分母與按讚率）。"""
    kpis = event_kpis(phase)
    kpis.update(feedback_kpis())
    return kpis


# --------------------------------------------------------------------------- #
# FIG-1 每日操作趨勢
# --------------------------------------------------------------------------- #

def daily_trend(phase=DEFAULT_PHASE):
    """TruncDate(occurred_at) 計數；只回有資料的日期（不補 0），依日期排序。"""
    rows = (
        event_queryset(phase)
        .annotate(day=TruncDate("occurred_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    result = []
    for row in rows:
        day = row["day"]
        if isinstance(day, str):  # 保險：不同 DB backend 可能回字串
            result.append({"date": day, "label": day[5:].replace("-", "/"), "count": row["count"]})
        elif day is None:
            continue
        else:
            result.append(
                {
                    "date": day.isoformat(),
                    "label": day.strftime("%m/%d"),
                    "count": row["count"],
                }
            )
    return {"rows": result, "n": sum(item["count"] for item in result), "day_count": len(result)}


# --------------------------------------------------------------------------- #
# FIG-2 事件類型排行（契約 9 種固定順序，缺的補 0）
# --------------------------------------------------------------------------- #

def event_type_ranking(phase=DEFAULT_PHASE):
    counts = {
        row["event_type"]: row["count"]
        for row in event_queryset(phase)
        .values("event_type")
        .annotate(count=Count("id"))
    }
    rows = [
        {"event_type": key, "label": label, "count": counts.get(key, 0)}
        for key, label in EVENT_TYPE_ORDER
    ]
    return {"rows": rows, "n": sum(row["count"] for row in rows)}


# --------------------------------------------------------------------------- #
# FIG-3 各頁面操作次數
# --------------------------------------------------------------------------- #

def page_ranking(phase=DEFAULT_PHASE):
    raw = {
        row["page_id"]: row["count"]
        for row in event_queryset(phase).values("page_id").annotate(count=Count("id"))
    }
    rows = [
        {"page_id": page_id, "label": page_label(page_id), "count": count}
        for page_id, count in raw.items()
    ]
    # 次數多的在前；同次數依中文頁名（穩定排序，報告可重現）
    rows.sort(key=lambda item: (-item["count"], item["label"]))
    return {"rows": rows, "n": sum(raw.values()), "page_count": len(rows)}


# --------------------------------------------------------------------------- #
# FIG-4 各頁面平均可見時間（秒；只算有效 visible_ms，缺資料不補 0）
# --------------------------------------------------------------------------- #

def average_visible_time(phase=DEFAULT_PHASE):
    rows = (
        event_queryset(phase)
        .filter(event_type="page_duration")
        .exclude(data__visible_ms__isnull=True)
        .values_list("page_id", "data", "occurred_at")
    )
    sums = {}
    first_seen = None
    last_seen = None
    for page_id, data, occurred_at in rows:
        value = data.get("visible_ms") if isinstance(data, dict) else None
        ms = parse_visible_ms(value)
        if ms is None:
            continue
        bucket = sums.setdefault(page_id, {"total_ms": 0, "n": 0})
        bucket["total_ms"] += ms
        bucket["n"] += 1
        if occurred_at is not None:
            if first_seen is None or occurred_at < first_seen:
                first_seen = occurred_at
            if last_seen is None or occurred_at > last_seen:
                last_seen = occurred_at

    result = []
    for page_id, bucket in sums.items():
        avg_ms = bucket["total_ms"] / bucket["n"]
        result.append(
            {
                "page_id": page_id,
                "label": page_label(page_id),
                "avg_seconds": round(avg_ms / 1000.0, 2),
                "n": bucket["n"],
                "total_ms": bucket["total_ms"],
            }
        )
    # 平均久的在前；同平均時有效 n 大的在前，再依頁名
    result.sort(key=lambda item: (-item["avg_seconds"], -item["n"], item["label"]))
    return {
        "rows": result,
        "valid_n": sum(item["n"] for item in result),
        "page_count": len(result),
        "range": make_range(_local_date(first_seen), _local_date(last_seen)),
    }


# --------------------------------------------------------------------------- #
# FIG-5 各頁面回饋比較（Feedback page_id × rating）
# --------------------------------------------------------------------------- #

def feedback_by_page():
    buckets = {}
    for row in feedback_queryset().values("page_id", "rating").annotate(count=Count("id")):
        bucket = buckets.setdefault(row["page_id"], {"like": 0, "dislike": 0})
        if row["rating"] in bucket:
            bucket[row["rating"]] += row["count"]
    rows = []
    for page_id, bucket in buckets.items():
        total = bucket["like"] + bucket["dislike"]
        rows.append(
            {
                "page_id": page_id,
                "label": page_label(page_id),
                "like": bucket["like"],
                "dislike": bucket["dislike"],
                "total": total,
                "like_rate": _rate(bucket["like"], total),
            }
        )
    rows.sort(key=lambda item: (-item["total"], -item["like"], item["label"]))
    return {
        "rows": rows,
        "n": sum(item["total"] for item in rows),
        "page_count": len(rows),
        "phase_applied": False,
    }


# --------------------------------------------------------------------------- #
# 資料區間／產生時間
# --------------------------------------------------------------------------- #

def make_range(start, end):
    """資料區間（給圖說用）：同一天只顯示一次日期，無資料回「無資料」。"""
    days = (end - start).days + 1 if start and end else 0
    if start and end:
        label = f"{start.isoformat()}（1 天）" if start == end else f"{start.isoformat()}～{end.isoformat()}（{days} 天）"
    else:
        label = "無資料"
    return {"start": start, "end": end, "days": days, "label": label}


def event_date_range(phase=DEFAULT_PHASE):
    agg = event_queryset(phase).aggregate(first=Min("occurred_at"), last=Max("occurred_at"))
    return make_range(_local_date(agg["first"]), _local_date(agg["last"]))


def feedback_date_range():
    agg = feedback_queryset().aggregate(first=Min("created_at"), last=Max("created_at"))
    return make_range(_local_date(agg["first"]), _local_date(agg["last"]))


# --------------------------------------------------------------------------- #
# 規則式摘要
# --------------------------------------------------------------------------- #

def _summary_top_page(pages, kpis):
    total = kpis["events_total"]
    rows = pages["rows"]
    if total == 0 or not rows:
        return {
            "key": "top_page",
            "label": "事件最多的頁面",
            "text": "所選階段尚無事件資料，無法比較頁面操作量。",
            "insufficient": True,
        }
    top = rows[0]
    if top["count"] < 3:
        return {
            "key": "top_page",
            "label": "事件最多的頁面",
            "text": f"樣本僅 n={top['count']}，不足以排名（目前最多為「{top['label']}」）。",
            "insufficient": True,
        }
    share = round(top["count"] * 100.0 / total, 1)
    return {
        "key": "top_page",
        "label": "事件最多的頁面",
        "text": f"事件最多的頁面是「{top['label']}」，{top['count']} 筆事件（全部 {total} 筆，占 {share:.1f}%）。",
        "insufficient": False,
    }


def _summary_longest_duration(durations):
    rows = durations["rows"]
    if not rows:
        return {
            "key": "longest_duration",
            "label": "平均可見時間最長的頁面",
            "text": "尚無有效停留時間資料（需 page_duration 且 data.visible_ms 可轉正整數）。",
            "insufficient": True,
        }
    top = rows[0]
    if top["n"] < 3:
        return {
            "key": "longest_duration",
            "label": "平均可見時間最長的頁面",
            "text": (
                f"樣本僅 n={top['n']}，不足以排名"
                f"（目前平均最長為「{top['label']}」{_format_seconds(top['avg_seconds'])} 秒）。"
            ),
            "insufficient": True,
        }
    return {
        "key": "longest_duration",
        "label": "平均可見時間最長的頁面",
        "text": (
            f"平均可見時間最長的是「{top['label']}」："
            f"{_format_seconds(top['avg_seconds'])} 秒（有效 n={top['n']}）。"
        ),
        "insufficient": False,
    }


def _summary_like_rate(kpis):
    total = kpis["feedback_total"]
    if total == 0:
        return {
            "key": "like_rate",
            "label": "整體按讚率",
            "text": "尚無回饋資料，無法計算按讚率。",
            "insufficient": True,
        }
    rate = kpis["like_rate"]
    return {
        "key": "like_rate",
        "label": "整體按讚率",
        "text": (
            f"整體按讚率 {_format_rate(rate)}"
            f"（{kpis['likes']} 讚／{total} 筆回饋，分母＝讚＋倒讚 {total}）。"
        ),
        "insufficient": False,
    }


def build_summary(kpis, pages, durations):
    return [
        _summary_top_page(pages, kpis),
        _summary_longest_duration(durations),
        _summary_like_rate(kpis),
    ]


# --------------------------------------------------------------------------- #
# 對外入口：一次組出整頁需要的資料
# --------------------------------------------------------------------------- #

def build_report(phase=DEFAULT_PHASE):
    phase = normalize_phase(phase)
    kpis = build_kpis(phase)
    daily = daily_trend(phase)
    event_types = event_type_ranking(phase)
    pages = page_ranking(phase)
    durations = average_visible_time(phase)
    feedback = feedback_by_page()
    report = {
        "phase": phase,
        "phase_label": phase_label(phase),
        "kpis": kpis,
        "daily": daily,
        "event_types": event_types,
        "pages": pages,
        "durations": durations,
        "feedback": feedback,
        "event_range": event_date_range(phase),
        "feedback_range": feedback_date_range(),
        "summary": build_summary(kpis, pages, durations),
        "has_event_data": kpis["events_total"] > 0,
        "has_feedback_data": kpis["feedback_total"] > 0,
        "generated_at": timezone.localtime().strftime("%Y-%m-%d %H:%M"),
        "limitations": {
            "event_not_person": LIMITATION_EVENT_NOT_PERSON,
            "no_zero_fill": LIMITATION_NO_ZERO_FILL,
            "feedback_no_phase": LIMITATION_FEEDBACK_NO_PHASE,
            "small_sample": LIMITATION_SMALL_SAMPLE,
        },
    }
    report["has_data"] = report["has_event_data"] or report["has_feedback_data"]
    return report


def chart_payload(report):
    """給模板 json_script 的純 JSON 資料（不手拼 JSON 字串）。"""
    return {
        "phase": report["phase"],
        "empty": not report["has_data"],
        "daily": {
            "labels": [row["label"] for row in report["daily"]["rows"]],
            "values": [row["count"] for row in report["daily"]["rows"]],
        },
        "eventTypes": {
            "labels": [row["label"] for row in report["event_types"]["rows"]],
            "values": [row["count"] for row in report["event_types"]["rows"]],
        },
        "pages": {
            "labels": [row["label"] for row in report["pages"]["rows"]],
            "values": [row["count"] for row in report["pages"]["rows"]],
        },
        "durations": {
            "labels": [row["label"] for row in report["durations"]["rows"]],
            "values": [row["avg_seconds"] for row in report["durations"]["rows"]],
            "n": [row["n"] for row in report["durations"]["rows"]],
        },
        "feedback": {
            "labels": [row["label"] for row in report["feedback"]["rows"]],
            "like": [row["like"] for row in report["feedback"]["rows"]],
            "dislike": [row["dislike"] for row in report["feedback"]["rows"]],
        },
    }


def feedback_rows_for_staff(limit=100):
    """staff 完整區：最新 N 筆回饋（含意見原文；公開區不得使用）。"""
    rows = feedback_queryset().order_by("-created_at", "-id")[:limit]
    return [
        {
            "created_at": row.created_at,
            "page_id": row.page_id,
            "page_label": page_label(row.page_id),
            "rating": row.rating,
            "rating_label": row.get_rating_display(),
            "comment": row.comment or "",
        }
        for row in rows
    ]
