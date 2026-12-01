"""HW2 事件與回饋 API（WS-1）。

契約：`docs/HW2_EVENT_CONTRACT.md` §5（CSRF 與匿名通道）、§6（後端 API 契約）。
欄位名稱、事件名稱與錯誤碼一律照契約，不得自創。

設計重點：
1. 兩個端點都用 `@csrf_exempt` 自管 CSRF，讓失敗也回契約 §6 的 JSON 錯誤格式：
   - 事件／一般 fetch：手動跑 `CsrfViewMiddleware.process_view`；失敗回 403 JSON
     （`code="csrf_failed"`）。
   - 事件／beacon（`Content-Type: text/plain` 或 `X-Requested-With: beacon`）：
     不驗 CSRF，改用 Origin／Referer 白名單（ALLOWED_HOSTS／CSRF_TRUSTED_ORIGINS）
     ＋縮小的事件白名單＋payload 大小上限，避免端點變成開放匿名寫入。
   - 回饋：一律驗 CSRF（無 beacon 通道），但同樣用 `_check_csrf` 回 403 JSON，
     不讓 `@csrf_protect` 的 HTML 403 破壞契約的錯誤格式。
2. 事件只從 `request.body` 解析 JSON（JSON fetch 與 beacon 的 `request.POST` 都是空的）。
3. `event_id` 是 DB 唯一鍵：先查再寫，並用 `transaction.atomic` ＋ `IntegrityError`
   收斂競態；重送一律回 200 `duplicated=true`，不新增資料列。
4. 發生時間一律轉 UTC aware 存入 DB（settings.USE_TZ=True）。

對應路由（`railway/urls.py`，由 WS-0 註冊）：
- `POST /api/events/` → `api_events`
- `POST /api/feedback/` → `api_feedback`
"""

import json
import uuid
from datetime import timezone as dt_timezone
from urllib.parse import urlsplit

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import CsrfViewMiddleware
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt

from .context_processors import PAGE_ID_MAP
from .models import Feedback, UIEvent

# --- 契約白名單（docs/HW2_EVENT_CONTRACT.md §2、§3、§5、§6）--------------------
#: 9 種合法事件（唯一來源：UIEvent.EVENT_TYPE_CHOICES，契約 §2）
EVENT_TYPES = frozenset(value for value, _label in UIEvent.EVENT_TYPE_CHOICES)
#: page_id 白名單＝契約 §3 的對照表（context processor 同一份）＋ unknown
PAGE_IDS = frozenset(PAGE_ID_MAP.values()) | {"unknown"}
#: test_phase 允許值（契約 §1；空字串代表未標記）
TEST_PHASES = frozenset({"", "dev", "acceptance", "real"})
#: beacon 通道縮小開放面（契約 §5.4）
BEACON_EVENT_TYPES = frozenset(
    {"page_duration", "nav_click", "filter_change", "button_click"}
)
#: 六個必填欄位（契約 §1、§6）
REQUIRED_EVENT_FIELDS = (
    "event_id",
    "session_id",
    "seq",
    "event_type",
    "page_id",
    "occurred_at",
)
#: Feedback rating 枚舉（契約 §6）
RATING_CHOICES = frozenset(value for value, _label in Feedback.RATING_CHOICES)

MAX_TARGET_ID_LENGTH = 64
MAX_UI_VERSION_LENGTH = 32
MAX_DATA_BYTES = 2048
MAX_COMMENT_LENGTH = 2000

DEFAULT_PORTS = {"http": 80, "https": 443}


# ---------------------------------------------------------------------------
# 共用小工具
# ---------------------------------------------------------------------------
def _json_error(message, code, status=400):
    """契約 §6 的統一錯誤格式。"""
    return JsonResponse(
        {"success": False, "message": message, "code": code},
        status=status,
    )


def _parse_json_body(request):
    """從 request.body 解析 JSON 物件；回傳 (payload, error_response)。"""
    try:
        raw = request.body
    except Exception:  # UnreadablePostError 等：客戶端中斷上傳
        return None, _json_error("無法讀取請求內容，請重送。", "invalid_json")
    if not raw:
        return None, _json_error("請求內容不可為空，必須是 JSON 物件。", "invalid_json")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None, _json_error("JSON 格式錯誤，無法解析請求內容。", "invalid_json")
    if not isinstance(payload, dict):
        return None, _json_error("請求內容必須是 JSON 物件（object）。", "not_object")
    return payload, None


def _parse_uuid(value):
    """合法 UUID（uuid.UUID 解析）才回傳 UUID 物件，否則 None。"""
    if isinstance(value, uuid.UUID):
        return value
    if not isinstance(value, str):
        return None
    try:
        return uuid.UUID(value.strip())
    except (AttributeError, TypeError, ValueError):
        return None


def _is_beacon(request):
    """判斷是否為 sendBeacon（或 fetch keepalive）送來的離頁事件。"""
    if (request.META.get("HTTP_X_REQUESTED_WITH") or "").strip().lower() == "beacon":
        return True
    return (request.content_type or "").strip().lower() == "text/plain"


def _host_matches(host, pattern):
    """比對 host 與 ALLOWED_HOSTS／CSRF_TRUSTED_ORIGINS 的 host 樣式。

    支援 Django 慣例：`example.com`（完全相同）、`.example.com`（本身與子網域）、
    `*.example.com`（子網域與本身）、`*`（全部）。大小寫與結尾點不敏感。
    """
    host = (host or "").strip().lower().rstrip(".")
    pattern = (pattern or "").strip().lower().rstrip(".")
    if not host or not pattern:
        return False
    if pattern == "*":
        return True
    if pattern.startswith("*."):
        return host == pattern[2:] or host.endswith(pattern[1:])
    if pattern.startswith("."):
        return host == pattern[1:] or host.endswith(pattern)
    return host == pattern


def _parse_origin(value):
    """把 Origin／Referer 解析成 (scheme, host, port)；無效回 None。"""
    text = (value or "").strip()
    # 瀏覽器在沙箱 iframe 會送 `Origin: null`，不可視為本站。
    if not text or text.lower() == "null":
        return None
    if "://" not in text:
        text = "//" + text
    try:
        parts = urlsplit(text)
    except ValueError:
        return None
    host = (parts.hostname or "").strip().lower().rstrip(".")
    if not host:
        return None
    try:
        port = parts.port
    except ValueError:
        return None
    return (parts.scheme or "").lower(), host, port


def _origin_allowed(request):
    """驗 beacon 的 Origin（沒有就看 Referer）：host 必須在 ALLOWED_HOSTS 或
    CSRF_TRUSTED_ORIGINS 內，且後者要 scheme＋host＋port 相符（支援萬用字元）。"""
    origin = (
        request.META.get("HTTP_ORIGIN") or request.META.get("HTTP_REFERER") or ""
    )
    parsed = _parse_origin(origin)
    if parsed is None:
        return False
    scheme, host, port = parsed

    # 1) ALLOWED_HOSTS：只比對 host（大小寫／連接埠不影響）
    if any(_host_matches(host, allowed) for allowed in settings.ALLOWED_HOSTS):
        return True

    # 2) CSRF_TRUSTED_ORIGINS：scheme＋host＋port 都要相符
    for entry in settings.CSRF_TRUSTED_ORIGINS:
        entry = (entry or "").strip()
        if not entry:
            continue
        if "://" not in entry:  # 設定值只寫 host 時，退化成 host 比對
            if _host_matches(host, entry):
                return True
            continue
        trusted = _parse_origin(entry)
        if trusted is None:
            continue
        trusted_scheme, trusted_host, trusted_port = trusted
        if trusted_scheme != scheme or not _host_matches(host, trusted_host):
            continue
        expected_port = (
            trusted_port if trusted_port is not None else DEFAULT_PORTS.get(trusted_scheme)
        )
        actual_port = port if port is not None else DEFAULT_PORTS.get(scheme)
        if expected_port == actual_port:
            return True
    return False


def _check_csrf(request):
    """手動跑標準 CSRF 檢查；通過回 None，失敗回 403 JSON（code=csrf_failed）。

    一般 fetch 可用 `X-CSRFToken` header 或 body 的 `csrfmiddlewaretoken`
    （後者由 process_view 讀 request.POST 處理）。
    """
    middleware = CsrfViewMiddleware(lambda _request: None)
    rejected = middleware.process_view(request, None, (), {})
    if rejected is None:
        return None
    return _json_error("CSRF 驗證失敗，請重新整理頁面後再試。", "csrf_failed", status=403)


def _duplicated_response(event_pk):
    return JsonResponse(
        {
            "success": True,
            "id": event_pk,
            "duplicated": True,
            "message": "event_id 已存在，未重複寫入。",
        }
    )


# ---------------------------------------------------------------------------
# 事件驗證
# ---------------------------------------------------------------------------
def _validate_event(payload, *, beacon):
    """驗證事件封包；回傳 (cleaned_dict, error_response)。"""
    # 1) 六個必填欄位（缺一即 missing_field:<name>；空白字串視同缺漏）
    for name in REQUIRED_EVENT_FIELDS:
        value = payload.get(name)
        if value is None or (isinstance(value, str) and not value.strip()):
            return None, _json_error(
                f"缺少必填欄位：{name}。", f"missing_field:{name}"
            )

    # 2) beacon 通道的縮小開放面（契約 §5.4）
    if beacon:
        event_type = payload["event_type"]
        if not isinstance(event_type, str) or event_type not in BEACON_EVENT_TYPES:
            return None, _json_error(
                "beacon 只接受 page_duration／nav_click／filter_change／button_click。",
                "beacon_event_not_allowed",
            )

    # 3) event_id／session_id 必須是合法 UUID
    event_id = _parse_uuid(payload["event_id"])
    if event_id is None:
        return None, _json_error(
            "event_id 必須是合法的 UUID。", "invalid_field:event_id"
        )
    session_id = _parse_uuid(payload["session_id"])
    if session_id is None:
        return None, _json_error(
            "session_id 必須是合法的 UUID。", "invalid_field:session_id"
        )

    # 4) seq 必須是 >= 1 的整數（bool 不算整數）
    seq = payload["seq"]
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        return None, _json_error(
            "seq 必須是大於等於 1 的整數。", "invalid_field:seq"
        )

    # 5) event_type 只能是契約 §2 的 9 個值
    event_type = payload["event_type"]
    if not isinstance(event_type, str) or event_type not in EVENT_TYPES:
        return None, _json_error(
            "event_type 不在契約 §2 的九種事件內。", "unknown_event_type"
        )

    # 6) page_id 只能是契約 §3 白名單（含 unknown）
    page_id = payload["page_id"]
    if not isinstance(page_id, str) or page_id not in PAGE_IDS:
        return None, _json_error(
            "page_id 不在契約 §3 的白名單內。", "unknown_page_id"
        )

    # 7) occurred_at 必須是帶時區的 ISO8601，DB 存 UTC
    raw_occurred_at = payload["occurred_at"]
    parsed_at = (
        parse_datetime(raw_occurred_at) if isinstance(raw_occurred_at, str) else None
    )
    if parsed_at is None or parsed_at.tzinfo is None or parsed_at.utcoffset() is None:
        return None, _json_error(
            "occurred_at 必須是含時區的 ISO8601 時間（例：Z 或 +08:00）。",
            "invalid_occurred_at",
        )
    occurred_at = parsed_at.astimezone(dt_timezone.utc)

    # 8) 選填欄位長度／枚舉
    target_id = payload.get("target_id")
    if target_id is None:
        target_id = ""
    if not isinstance(target_id, str):
        return None, _json_error("target_id 必須是字串。", "invalid_field:target_id")
    target_id = target_id.strip()
    if len(target_id) > MAX_TARGET_ID_LENGTH:
        return None, _json_error(
            f"target_id 不可超過 {MAX_TARGET_ID_LENGTH} 字。",
            "invalid_field:target_id",
        )

    ui_version = payload.get("ui_version")
    if ui_version is None:
        ui_version = ""
    if not isinstance(ui_version, str):
        return None, _json_error("ui_version 必須是字串。", "invalid_field:ui_version")
    ui_version = ui_version.strip()
    if len(ui_version) > MAX_UI_VERSION_LENGTH:
        return None, _json_error(
            f"ui_version 不可超過 {MAX_UI_VERSION_LENGTH} 字。",
            "invalid_field:ui_version",
        )

    test_phase = payload.get("test_phase")
    if test_phase is None:
        test_phase = ""
    if not isinstance(test_phase, str) or test_phase.strip() not in TEST_PHASES:
        return None, _json_error(
            "test_phase 只能取 dev／acceptance／real 或空字串。",
            "invalid_field:test_phase",
        )
    test_phase = test_phase.strip()

    # 9) data 必須是物件，且序列化後 <= 2 KB（契約 §1、§2）
    data = payload.get("data")
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return None, _json_error("data 必須是 JSON 物件（object）。", "invalid_field:data")
    try:
        encoded_data = json.dumps(data, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError):
        return None, _json_error("data 無法序列化為 JSON。", "invalid_field:data")
    if len(encoded_data) > MAX_DATA_BYTES:
        return None, _json_error(
            f"data 超過 {MAX_DATA_BYTES} bytes 上限。", "payload_too_large"
        )

    cleaned = {
        "event_id": str(event_id),
        "session_id": str(session_id),
        "seq": seq,
        "event_type": event_type,
        "page_id": page_id,
        "target_id": target_id,
        "occurred_at": occurred_at,
        "ui_version": ui_version,
        "test_phase": test_phase,
        "data": data,
    }
    return cleaned, None


# ---------------------------------------------------------------------------
# 端點
# ---------------------------------------------------------------------------
@csrf_exempt
def api_events(request):
    """POST /api/events/ — 單筆使用者行為事件（六必填＋event_id 去重）。"""
    if request.method != "POST":
        return _json_error("只接受 POST 請求。", "method_not_allowed", status=405)

    beacon = _is_beacon(request)
    if beacon:
        # sendBeacon 不能帶 header，故走 Origin／Referer 白名單（契約 §5.4）
        if not _origin_allowed(request):
            return _json_error(
                "beacon 來源不在允許清單（Origin／Referer 驗證失敗）。",
                "bad_origin",
                status=403,
            )
    else:
        csrf_error = _check_csrf(request)
        if csrf_error is not None:
            return csrf_error

    payload, error = _parse_json_body(request)
    if error is not None:
        return error

    cleaned, error = _validate_event(payload, beacon=beacon)
    if error is not None:
        return error

    # event_id 去重：先查再寫，並用唯一鍵收斂競態（契約 §6、稽核 R7）
    existing = UIEvent.objects.filter(event_id=cleaned["event_id"]).only("id").first()
    if existing is not None:
        return _duplicated_response(existing.pk)

    try:
        with transaction.atomic():
            event = UIEvent.objects.create(**cleaned)
    except IntegrityError:
        existing = (
            UIEvent.objects.filter(event_id=cleaned["event_id"]).only("id").first()
        )
        if existing is None:
            return _json_error("事件寫入失敗，請稍後重試。", "server_error", status=500)
        return _duplicated_response(existing.pk)

    return JsonResponse(
        {
            "success": True,
            "id": event.pk,
            "duplicated": False,
            "message": "事件已記錄。",
        }
    )


@csrf_exempt
def api_feedback(request):
    """POST /api/feedback/ — 頁面讚／倒讚＋文字意見（契約 §6）。

    CSRF 用顯式 `_check_csrf`（不用 `@csrf_protect`），失敗才能回契約 §6 要求的
    JSON 錯誤格式；保護強度不變（一般 POST 仍必須帶合法 CSRF token）。
    """
    if request.method != "POST":
        return _json_error("只接受 POST 請求。", "method_not_allowed", status=405)

    csrf_error = _check_csrf(request)
    if csrf_error is not None:
        return csrf_error

    payload, error = _parse_json_body(request)
    if error is not None:
        return error

    page_id = payload.get("page_id")
    if page_id is None or (isinstance(page_id, str) and not page_id.strip()):
        return _json_error("缺少必填欄位：page_id。", "missing_field:page_id")
    if not isinstance(page_id, str) or page_id not in PAGE_IDS:
        return _json_error("page_id 不在契約 §3 的白名單內。", "unknown_page_id")

    rating = payload.get("rating")
    if not isinstance(rating, str) or rating not in RATING_CHOICES:
        return _json_error("rating 只能是 like 或 dislike。", "invalid_rating")

    comment = payload.get("comment")
    if comment is None:
        comment = ""
    if not isinstance(comment, str):
        return _json_error("comment 必須是字串。", "invalid_field:comment")
    comment = comment.strip()
    if not comment:
        return _json_error("意見內容不可空白。", "empty_comment")
    if len(comment) > MAX_COMMENT_LENGTH:
        return _json_error(
            f"意見內容不可超過 {MAX_COMMENT_LENGTH} 字。", "comment_too_long"
        )

    # 只寫 page_id／rating／comment（models 由 WS-0 建立，不得改欄位）
    feedback = Feedback.objects.create(
        page_id=page_id, rating=rating, comment=comment
    )
    return JsonResponse(
        {"success": True, "message": "感謝你的回饋", "id": feedback.pk}
    )
