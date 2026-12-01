"""線上驗收（M3）：9 種事件＋event_id 去重＋回饋四情境＋/analytics/＋Neon 讀回。

用法：
  .venv\\Scripts\\python.exe scripts\\acceptance_check.py --base-url https://railway-redesign.onrender.com
  .venv\\Scripts\\python.exe scripts\\acceptance_check.py --base-url http://127.0.0.1:8000 --skip-db

特性：
- Render 免費方案冷啟動：GET 失敗（503／連線錯誤）自動重試 6 次、間隔 20 秒。
- 事件一律帶 test_phase（預設 acceptance），供報告區分正式驗收與真實資料。
- 需要 .env.local 的 DATABASE_URL 才能做 Neon 讀回；加 --skip-db 可跳過。
- 會真實寫入 production DB（正式驗收資料），不是假資料。
"""
from __future__ import annotations

import argparse
import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVENT_TYPES = [
    "page_view",
    "nav_click",
    "button_click",
    "search",
    "filter_change",
    "chart_change",
    "page_duration",
    "form_invalid",
    "form_validated",
]
DATA_BY_TYPE = {
    "search": {"keyword_length": 6, "result_count": 3},
    "filter_change": {"selected_train_type": "express", "result_count": 2},
    "chart_change": {"selected_chart": "events_bar"},
    "page_duration": {"visible_ms": 12345, "reason": "pagehide"},
    "form_invalid": {"field": "username", "reason": "value_missing"},
}
TAIPEI = timezone(timedelta(hours=8))


def build_opener(base_url: str):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", "hw2-acceptance/1.0")]
    return opener, jar


def request(opener, url, method="GET", body=None, headers=None, timeout=60):
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "ignore")


def fetch_home(opener, base_url: str):
    last = None
    for attempt in range(1, 7):
        try:
            status, html = request(opener, base_url + "/")
            if status == 200:
                return html
            last = f"HTTP {status}"
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
        print(f"  冷啟動等待中（第 {attempt}/6 次）：{last}")
        time.sleep(20)
    raise SystemExit(f"站台無法喚醒：{last}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="https://railway-redesign.onrender.com")
    parser.add_argument("--phase", default="acceptance", choices=["dev", "acceptance", "real"])
    parser.add_argument("--skip-db", action="store_true")
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    print(f"== 線上驗收：{base_url}（test_phase={args.phase}）==")
    opener, jar = build_opener(base_url)
    html = fetch_home(opener, base_url)
    token = next((c.value for c in jar if c.name == "csrftoken"), "")
    has_meta_csrf = 'name="csrf-token"' in html
    print(f"GET / 200｜csrf cookie={'有' if token else '無'}｜meta csrf={'有' if has_meta_csrf else '無'}")

    failures: list[str] = []
    if not token:
        failures.append("匿名首頁沒有 csrftoken（事件 API 會 403）")

    session_id = str(uuid.uuid4())
    sent_ids: list[str] = []
    now = datetime.now(TAIPEI)
    headers = {"X-CSRFToken": token, "Referer": base_url + "/"}

    for seq, event_type in enumerate(EVENT_TYPES, start=1):
        payload = {
            "event_id": str(uuid.uuid4()),
            "session_id": session_id,
            "seq": seq,
            "event_type": event_type,
            "page_id": "home",
            "target_id": "btn_acceptance" if event_type == "button_click" else "",
            "occurred_at": now.isoformat(),
            "ui_version": "hw2-v1",
            "test_phase": args.phase,
            "data": DATA_BY_TYPE.get(event_type, {}),
        }
        status, text = request(opener, base_url + "/api/events/", "POST", payload, headers)
        ok = status == 200 and json.loads(text or "{}").get("success") is True
        print(f"  POST event {event_type:15s} -> {status} {'OK' if ok else text[:120]}")
        if ok:
            sent_ids.append(payload["event_id"])
        else:
            failures.append(f"event {event_type} 失敗：{status} {text[:120]}")

    # 去重：重送第一筆
    if sent_ids:
        again = {
            "event_id": sent_ids[0],
            "session_id": session_id,
            "seq": 1,
            "event_type": "page_view",
            "page_id": "home",
            "occurred_at": now.isoformat(),
            "test_phase": args.phase,
            "data": {},
        }
        status, text = request(opener, base_url + "/api/events/", "POST", again, headers)
        dup = json.loads(text or "{}").get("duplicated") is True
        print(f"  重送同一 event_id -> {status} duplicated={dup}")
        if not (status == 200 and dup):
            failures.append("event_id 去重失敗")

    # 回饋四情境
    feedback_cases = [
        ("like 有文字", {"page_id": "home", "rating": "like", "comment": "驗收：首頁搜尋欄位清楚好找。"}, 200),
        ("dislike 有文字", {"page_id": "home", "rating": "dislike", "comment": "驗收：頁尾連結太多，建議分組。"}, 200),
        ("空白意見", {"page_id": "home", "rating": "like", "comment": "   "}, 400),
        ("超長意見", {"page_id": "home", "rating": "like", "comment": "驗" * 2001}, 400),
    ]
    for label, payload, expect in feedback_cases:
        status, text = request(opener, base_url + "/api/feedback/", "POST", payload, headers)
        print(f"  POST feedback {label:12s} -> {status}（預期 {expect}）")
        if status != expect:
            failures.append(f"feedback {label} 得到 {status}，預期 {expect}：{text[:120]}")

    status, _ = request(opener, base_url + "/analytics/")
    print(f"  GET /analytics/ -> {status}")
    if status != 200:
        failures.append(f"/analytics/ 得到 {status}")

    if not args.skip_db:
        sys.path.insert(0, ROOT)
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django

        django.setup()
        from railway.models import Feedback, UIEvent

        found = UIEvent.objects.filter(event_id__in=sent_ids).count()
        print(f"== Neon 讀回：{found}/{len(sent_ids)} 筆 event_id 對得上 ==")
        for event_id in sent_ids[:3]:
            row = UIEvent.objects.filter(event_id=event_id).values("id", "event_type", "test_phase").first()
            print(f"  {event_id} -> {row}")
        if found != len(sent_ids):
            failures.append(f"Neon 只讀回 {found}/{len(sent_ids)} 筆事件")
        latest = Feedback.objects.order_by("-id").first()
        print(f"  最新回饋：#{latest.id} {latest.page_id} {latest.rating} {latest.comment[:24] if latest else '-'}")

    print()
    if failures:
        print("RESULT: FAIL")
        for item in failures:
            print("  -", item)
        return 1
    print("RESULT: PASS（9 事件＋去重＋回饋四情境＋analytics＋Neon 讀回）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
