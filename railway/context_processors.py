"""全站共用樣板變數：服務狀態、字級、page_id 對應（HW2 事件契約 §3）。"""

import os

from django.conf import settings
from django.utils import timezone

from .models import ServiceStatus

# url name -> page_id（docs/HW2_EVENT_CONTRACT.md §3 凍結白名單）
PAGE_ID_MAP = {
    "home": "home",
    "search": "search",
    "results": "results",
    "compare": "compare",
    "fares": "fares",
    "booking_carriage": "carriage",
    "booking_ticket": "ticket",
    "booking_passenger": "passenger",
    "booking_complete": "complete",
    "status": "status",
    "my_bookings": "my_bookings",
    "profile": "profile",
    "login": "login",
    "signup": "signup",
    # HW2 公開唯讀統計頁：chart_change 的唯一落點（契約 §3 補列）
    "analytics": "analytics",
}

# 不追蹤的 url name（契約 §3）：這幾頁不載入事件、不送 page_view
EXCLUDED_URL_NAMES = {
    "health",
    "station_search",
    "booking_qr",
    "cancel_booking",
    "logout",
}

UI_VERSION = "hw2-v1"
DEFAULT_PAGE_ID = "unknown"


def resolve_page_id(request):
    """由 resolver_match 取得 url name 並映射成 page_id；未列出者回 unknown。"""
    match = getattr(request, "resolver_match", None)
    if match is None:
        return DEFAULT_PAGE_ID
    url_name = getattr(match, "url_name", "") or ""
    return PAGE_ID_MAP.get(url_name, DEFAULT_PAGE_ID)


def global_context(request):
    service_status = (
        ServiceStatus.objects.filter(system="booking", is_active=True).order_by("-updated_at").first()
    )
    font_scale = "normal"
    if request.GET.get("mode") == "large":
        font_scale = "lg"
    elif request.user.is_authenticated and getattr(request.user, "preferred_font_scale", "normal") == "lg":
        font_scale = "lg"

    match = getattr(request, "resolver_match", None)
    url_name = getattr(match, "url_name", "") or ""
    namespace = getattr(match, "app_name", "") or ""
    page_id = PAGE_ID_MAP.get(url_name, DEFAULT_PAGE_ID)
    # 只追蹤本站前台頁面；admin／排除清單／非 railway app 一律關閉
    track_enabled = page_id != DEFAULT_PAGE_ID and namespace != "admin" and url_name not in EXCLUDED_URL_NAMES

    return {
        "service_status": service_status,
        "font_scale": font_scale,
        # 大字模式（?mode=large 或會員偏好）給 body 加 class，讓版面跟著加寬而不是跑版
        "body_class": "fs-large" if font_scale == "lg" else "",
        "current_year": timezone.localdate().year,
        "nav_name": url_name,
        "page_id": page_id,
        "track_enabled": track_enabled,
        "ui_version": UI_VERSION,
        "test_phase": (os.getenv("HW2_TEST_PHASE", "real") or "real").strip(),
        # 除錯面板只在 DEBUG 或 staff 顯示（契約 §7.6／稽核 R12）
        "track_debug": bool(settings.DEBUG) or bool(getattr(request.user, "is_staff", False)),
    }
