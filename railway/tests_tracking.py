"""HW2 事件／回饋 API 測試（WS-1）。

契約：`docs/HW2_EVENT_CONTRACT.md` §5（CSRF／beacon）、§6（API 契約）。
範圍：POST /api/events/、POST /api/feedback/ 的正反例、去重、CSRF、beacon 通道。

測試資料只進 Django 測試資料庫（test_neondb，--keepdb），不寫 production 資料表。
"""

import json
import re
import uuid
from datetime import timedelta, timezone as dt_timezone

from django.conf import settings
from django.test import Client, TestCase
from django.utils.dateparse import parse_datetime

from .models import Feedback, UIEvent

EVENTS_URL = "/api/events/"
FEEDBACK_URL = "/api/feedback/"


def event_payload(**overrides):
    """契約 §1 的合法事件封包；用 overrides 覆寫要測的欄位。"""
    payload = {
        "event_id": str(uuid.uuid4()),
        "session_id": str(uuid.uuid4()),
        "seq": 1,
        "event_type": "page_view",
        "page_id": "home",
        "occurred_at": "2026-12-03T14:05:11.482+08:00",
        "target_id": "",
        "ui_version": "hw2-v1",
        "test_phase": "dev",
        "data": {},
    }
    payload.update(overrides)
    return payload


def feedback_payload(**overrides):
    payload = {"page_id": "results", "rating": "like", "comment": "篩選很好用"}
    payload.update(overrides)
    return payload


def data_with_encoded_size(size_bytes):
    """產生 json.dumps(ensure_ascii=False) 後剛好 size_bytes 的 data（ASCII 填充）。"""
    overhead = len(json.dumps({"pad": ""}, ensure_ascii=False).encode("utf-8"))
    return {"pad": "x" * (size_bytes - overhead)}


class ApiTestBase(TestCase):
    """共用：以 Client(enforce_csrf_checks=True) 先 GET 取得 csrf cookie 與 meta token。"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        probe = Client(enforce_csrf_checks=True)
        response = probe.get("/")
        if response.status_code != 200:
            raise AssertionError(f"GET / 應為 200，實際 {response.status_code}")
        cookie = probe.cookies.get(settings.CSRF_COOKIE_NAME)
        if cookie is None or not cookie.value:
            raise AssertionError("GET / 沒有設定 csrftoken cookie（base.html 匿名通道未成立）")
        cls.csrf_cookie_value = cookie.value
        # fetch 走的是 base.html 的 <meta name="csrf-token">，實際驗一次
        match = re.search(
            r'<meta name="csrf-token" content="([^"]*)"', response.content.decode("utf-8")
        )
        cls.csrf_header_token = match.group(1) if match else cookie.value
        if not cls.csrf_header_token:
            raise AssertionError("base.html 的 csrf-token meta 是空的")

    def csrf_client(self):
        """帶合法 csrf cookie 的 client；POST 時再附 X-CSRFToken header。"""
        client = Client(enforce_csrf_checks=True)
        client.cookies[settings.CSRF_COOKIE_NAME] = self.csrf_cookie_value
        return client

    def post_json(self, client, url, payload, *, with_csrf=True, **extra):
        headers = dict(extra)
        if with_csrf:
            headers["HTTP_X_CSRFTOKEN"] = self.csrf_header_token
        return client.post(
            url,
            data=json.dumps(payload),
            content_type="application/json",
            **headers,
        )

    def post_beacon(self, payload, *, origin="http://testserver", referer=None, **extra):
        """模擬 navigator.sendBeacon（文字 body，無自訂 CSRF header）。"""
        headers = dict(extra)
        if origin is not None:
            headers["HTTP_ORIGIN"] = origin
        if referer is not None:
            headers["HTTP_REFERER"] = referer
        return Client().post(
            EVENTS_URL,
            data=json.dumps(payload),
            content_type="text/plain;charset=UTF-8",
            **headers,
        )


# ---------------------------------------------------------------------------
# ① 方法與 JSON 解析
# ---------------------------------------------------------------------------
class EventApiHttpTests(ApiTestBase):
    def test_only_post_is_allowed(self):
        for method in ("get", "put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.csrf_client(), method)(EVENTS_URL)
                self.assertEqual(response.status_code, 405)
                body = response.json()
                self.assertFalse(body["success"])
                self.assertEqual(body["code"], "method_not_allowed")

    def test_invalid_json_body(self):
        client = self.csrf_client()
        for raw in ("{not json", "{}extra", ""):
            with self.subTest(raw=raw):
                response = client.post(
                    EVENTS_URL,
                    data=raw,
                    content_type="application/json",
                    HTTP_X_CSRFTOKEN=self.csrf_header_token,
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "invalid_json")
                self.assertFalse(response.json()["success"])

    def test_non_object_json_body(self):
        client = self.csrf_client()
        for raw in ("[1, 2, 3]", '"abc"', "123", "null"):
            with self.subTest(raw=raw):
                response = client.post(
                    EVENTS_URL,
                    data=raw,
                    content_type="application/json",
                    HTTP_X_CSRFTOKEN=self.csrf_header_token,
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "not_object")


# ---------------------------------------------------------------------------
# ② 必填欄位與欄位驗證
# ---------------------------------------------------------------------------
class EventApiValidationTests(ApiTestBase):
    def test_each_required_field_missing(self):
        client = self.csrf_client()
        for field in (
            "event_id",
            "session_id",
            "seq",
            "event_type",
            "page_id",
            "occurred_at",
        ):
            with self.subTest(field=field):
                payload = event_payload()
                del payload[field]
                response = self.post_json(client, EVENTS_URL, payload)
                self.assertEqual(response.status_code, 400)
                body = response.json()
                self.assertFalse(body["success"])
                self.assertEqual(body["code"], f"missing_field:{field}")

    def test_required_string_field_blank_is_missing(self):
        client = self.csrf_client()
        payload = event_payload(event_id="   ")
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "missing_field:event_id")

    def test_invalid_uuid_fields(self):
        client = self.csrf_client()
        for field in ("event_id", "session_id"):
            with self.subTest(field=field):
                payload = event_payload(**{field: "not-a-uuid"})
                response = self.post_json(client, EVENTS_URL, payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], f"invalid_field:{field}")

    def test_invalid_seq(self):
        client = self.csrf_client()
        for seq in (0, -1, "1", 1.5, True):
            with self.subTest(seq=seq):
                payload = event_payload(seq=seq)
                response = self.post_json(client, EVENTS_URL, payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "invalid_field:seq")

    def test_unknown_event_type(self):
        client = self.csrf_client()
        for event_type in ("page_scroll", "PAGE_VIEW", 123):
            with self.subTest(event_type=event_type):
                payload = event_payload(event_type=event_type)
                response = self.post_json(client, EVENTS_URL, payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "unknown_event_type")

    def test_unknown_page_id(self):
        client = self.csrf_client()
        for page_id in ("admin", "booking", "HOME"):
            with self.subTest(page_id=page_id):
                payload = event_payload(page_id=page_id)
                response = self.post_json(client, EVENTS_URL, payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "unknown_page_id")

    def test_naive_occurred_at_rejected(self):
        client = self.csrf_client()
        for occurred_at in ("2026-12-03T14:05:11.482", "2026-12-03 14:05:11"):
            with self.subTest(occurred_at=occurred_at):
                payload = event_payload(occurred_at=occurred_at)
                response = self.post_json(client, EVENTS_URL, payload)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "invalid_occurred_at")

    def test_unparsable_occurred_at_rejected(self):
        client = self.csrf_client()
        payload = event_payload(occurred_at="not-a-date")
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_occurred_at")

    def test_data_over_2kb_rejected(self):
        client = self.csrf_client()
        payload = event_payload(data=data_with_encoded_size(2049))
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "payload_too_large")
        self.assertEqual(UIEvent.objects.count(), 0)

    def test_data_boundary_2048_accepted(self):
        client = self.csrf_client()
        payload = event_payload(data=data_with_encoded_size(2048))
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UIEvent.objects.count(), 1)

    def test_data_must_be_object(self):
        client = self.csrf_client()
        payload = event_payload(data=[1, 2, 3])
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_field:data")

    def test_target_id_too_long(self):
        client = self.csrf_client()
        payload = event_payload(target_id="x" * 65)
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_field:target_id")

    def test_ui_version_too_long(self):
        client = self.csrf_client()
        payload = event_payload(ui_version="v" * 33)
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_field:ui_version")

    def test_invalid_test_phase(self):
        client = self.csrf_client()
        payload = event_payload(test_phase="production")
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_field:test_phase")


# ---------------------------------------------------------------------------
# ③ CSRF：一般 fetch 走標準 CSRF 檢查
# ---------------------------------------------------------------------------
class EventApiCsrfTests(ApiTestBase):
    def test_missing_csrf_cookie_and_token_is_403(self):
        response = Client(enforce_csrf_checks=True).post(
            EVENTS_URL,
            data=json.dumps(event_payload()),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        body = response.json()
        self.assertFalse(body["success"])
        self.assertEqual(body["code"], "csrf_failed")
        self.assertEqual(UIEvent.objects.count(), 0)

    def test_csrf_cookie_without_header_is_403(self):
        client = self.csrf_client()  # 有 cookie 但沒有 X-CSRFToken
        response = client.post(
            EVENTS_URL,
            data=json.dumps(event_payload()),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "csrf_failed")

    def test_valid_csrf_and_payload_is_saved(self):
        client = self.csrf_client()
        payload = event_payload(
            event_type="search",
            page_id="results",
            target_id="search_results",
            data={"keyword_length": 4, "result_count": 7},
        )
        response = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertFalse(body["duplicated"])

        self.assertEqual(UIEvent.objects.count(), 1)
        event = UIEvent.objects.get()
        self.assertEqual(body["id"], event.pk)
        self.assertEqual(event.event_id, payload["event_id"])
        self.assertEqual(event.session_id, payload["session_id"])
        self.assertEqual(event.seq, 1)
        self.assertEqual(event.event_type, "search")
        self.assertEqual(event.page_id, "results")
        self.assertEqual(event.target_id, "search_results")
        self.assertEqual(event.ui_version, "hw2-v1")
        self.assertEqual(event.test_phase, "dev")
        self.assertEqual(event.data, {"keyword_length": 4, "result_count": 7})
        # occurred_at 以 UTC aware 入庫
        expected = parse_datetime("2026-12-03T14:05:11.482+08:00").astimezone(
            dt_timezone.utc
        )
        self.assertEqual(event.occurred_at, expected)
        self.assertEqual(event.occurred_at.utcoffset(), timedelta(0))


# ---------------------------------------------------------------------------
# ④ event_id 去重
# ---------------------------------------------------------------------------
class EventApiDeduplicationTests(ApiTestBase):
    def test_duplicate_event_id_returns_existing_without_insert(self):
        client = self.csrf_client()
        payload = event_payload(event_type="page_duration", data={"visible_ms": 1200})

        first = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(first.status_code, 200)
        first_body = first.json()
        self.assertFalse(first_body["duplicated"])

        second = self.post_json(client, EVENTS_URL, payload)
        self.assertEqual(second.status_code, 200)
        second_body = second.json()
        self.assertTrue(second_body["success"])
        self.assertTrue(second_body["duplicated"])
        self.assertEqual(second_body["id"], first_body["id"])
        self.assertEqual(UIEvent.objects.count(), 1)


# ---------------------------------------------------------------------------
# ⑤ beacon 通道（sendBeacon 無 header → Origin 白名單＋縮小事件白名單）
# ---------------------------------------------------------------------------
class EventApiBeaconTests(ApiTestBase):
    def test_beacon_without_origin_is_403(self):
        payload = event_payload(
            event_type="page_duration", data={"visible_ms": 900, "reason": "hidden"}
        )
        response = self.post_beacon(payload, origin=None)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "bad_origin")
        self.assertEqual(UIEvent.objects.count(), 0)

    def test_beacon_with_untrusted_origin_is_403(self):
        payload = event_payload(
            event_type="page_duration", data={"visible_ms": 900, "reason": "hidden"}
        )
        response = self.post_beacon(payload, origin="http://evil.example.com")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "bad_origin")
        self.assertEqual(UIEvent.objects.count(), 0)

    def test_beacon_allowed_event_is_saved(self):
        payload = event_payload(
            event_type="page_duration",
            page_id="results",
            target_id="",
            occurred_at="2026-12-03T06:05:11.482Z",
            data={"visible_ms": 1500, "reason": "pagehide"},
        )
        response = self.post_beacon(payload, origin="http://testserver")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertFalse(body["duplicated"])
        self.assertEqual(UIEvent.objects.count(), 1)
        event = UIEvent.objects.get()
        self.assertEqual(event.event_type, "page_duration")
        self.assertEqual(event.data, {"visible_ms": 1500, "reason": "pagehide"})
        self.assertEqual(
            event.occurred_at,
            parse_datetime("2026-12-03T06:05:11.482Z").astimezone(dt_timezone.utc),
        )

    def test_beacon_accepts_localhost_origin(self):
        payload = event_payload(event_type="nav_click", target_id="nav_search")
        response = self.post_beacon(payload, origin="http://localhost:8000")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UIEvent.objects.count(), 1)

    def test_beacon_accepts_referer_when_origin_absent(self):
        payload = event_payload(event_type="button_click", target_id="btn_submit_search")
        response = self.post_beacon(
            payload, origin=None, referer="http://testserver/search/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UIEvent.objects.count(), 1)

    def test_beacon_rejects_non_allowed_event_type(self):
        # 契約 §5.4 的 beacon 白名單：page_duration／nav_click／filter_change／button_click
        for event_type in (
            "page_view",
            "search",
            "chart_change",
            "form_invalid",
            "form_validated",
        ):
            with self.subTest(event_type=event_type):
                payload = event_payload(event_type=event_type)
                response = self.post_beacon(payload, origin="http://testserver")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "beacon_event_not_allowed")
        self.assertEqual(UIEvent.objects.count(), 0)

    def test_beacon_allows_nav_click(self):
        # nav_click 在契約 §5.4 的 beacon 白名單內（離頁時最後一筆點擊可能只剩 beacon 送得出去）
        payload = event_payload(event_type="nav_click", target_id="nav_fares")
        response = self.post_beacon(payload, origin="http://testserver")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UIEvent.objects.count(), 1)

    def test_beacon_detected_by_x_requested_with_header(self):
        """sendBeacon 不支援時的 fetch(keepalive) 會帶 X-Requested-With: beacon。"""
        payload = event_payload(event_type="filter_change", target_id="filter_date_results")
        response = Client().post(
            EVENTS_URL,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_ORIGIN="http://testserver",
            HTTP_X_REQUESTED_WITH="beacon",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UIEvent.objects.count(), 1)

    def test_beacon_still_validates_payload(self):
        payload = event_payload(event_type="page_duration")
        del payload["event_id"]
        response = self.post_beacon(payload, origin="http://testserver")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "missing_field:event_id")

    def test_beacon_invalid_json_is_400(self):
        response = Client().post(
            EVENTS_URL,
            data="{not json",
            content_type="text/plain",
            HTTP_ORIGIN="http://testserver",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_json")


# ---------------------------------------------------------------------------
# ⑥ 回饋 API
# ---------------------------------------------------------------------------
class FeedbackApiTests(ApiTestBase):
    def test_like_is_saved_and_comment_trimmed(self):
        client = self.csrf_client()
        response = self.post_json(
            client,
            FEEDBACK_URL,
            feedback_payload(rating="like", comment="  篩選很清楚  "),
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["message"], "感謝你的回饋")
        self.assertEqual(Feedback.objects.count(), 1)
        feedback = Feedback.objects.get()
        self.assertEqual(body["id"], feedback.pk)
        self.assertEqual(feedback.page_id, "results")
        self.assertEqual(feedback.rating, "like")
        self.assertEqual(feedback.comment, "篩選很清楚")

    def test_dislike_is_saved(self):
        client = self.csrf_client()
        response = self.post_json(
            client,
            FEEDBACK_URL,
            feedback_payload(page_id="home", rating="dislike", comment="找不到無障礙說明"),
        )
        self.assertEqual(response.status_code, 200)
        feedback = Feedback.objects.get()
        self.assertEqual(feedback.page_id, "home")
        self.assertEqual(feedback.rating, "dislike")
        self.assertEqual(feedback.comment, "找不到無障礙說明")

    def test_empty_comment_rejected(self):
        client = self.csrf_client()
        for comment in ("", "   "):
            with self.subTest(comment=repr(comment)):
                response = self.post_json(
                    client, FEEDBACK_URL, feedback_payload(comment=comment)
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "empty_comment")
        self.assertEqual(Feedback.objects.count(), 0)

    def test_comment_too_long_rejected(self):
        client = self.csrf_client()
        response = self.post_json(
            client, FEEDBACK_URL, feedback_payload(comment="字" * 2001)
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "comment_too_long")
        self.assertEqual(Feedback.objects.count(), 0)

    def test_comment_max_length_accepted(self):
        client = self.csrf_client()
        response = self.post_json(
            client, FEEDBACK_URL, feedback_payload(comment="字" * 2000)
        )
        self.assertEqual(response.status_code, 200)
        feedback = Feedback.objects.get()
        self.assertEqual(len(feedback.comment), 2000)

    def test_invalid_rating_rejected(self):
        client = self.csrf_client()
        for rating in ("love", "LIKE", "", 1):
            with self.subTest(rating=rating):
                response = self.post_json(
                    client, FEEDBACK_URL, feedback_payload(rating=rating)
                )
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], "invalid_rating")

    def test_unknown_page_id_rejected(self):
        client = self.csrf_client()
        for page_id in ("admin", "booking", ""):
            with self.subTest(page_id=page_id):
                response = self.post_json(
                    client, FEEDBACK_URL, feedback_payload(page_id=page_id)
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(
                    response.json()["code"],
                    {"unknown_page_id", "missing_field:page_id"},
                )

    def test_missing_page_id_rejected(self):
        client = self.csrf_client()
        payload = feedback_payload()
        del payload["page_id"]
        response = self.post_json(client, FEEDBACK_URL, payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "missing_field:page_id")

    def test_missing_csrf_returns_json_403(self):
        """回饋端點也要回契約 §6 的 JSON 錯誤格式（不是 Django 的 HTML 403）。"""
        response = Client(enforce_csrf_checks=True).post(
            FEEDBACK_URL,
            data=json.dumps(feedback_payload()),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response["Content-Type"], "application/json")
        body = response.json()
        self.assertFalse(body["success"])
        self.assertEqual(body["code"], "csrf_failed")
        self.assertTrue(body["message"])
        self.assertEqual(Feedback.objects.count(), 0)

    def test_csrf_cookie_without_header_returns_json_403(self):
        """有 cookie 但沒有 X-CSRFToken：仍然是 403 JSON（先驗 CSRF，不落到 400 解析錯誤）。"""
        client = self.csrf_client()
        response = client.post(
            FEEDBACK_URL,
            data=json.dumps(feedback_payload()),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response["Content-Type"], "application/json")
        self.assertEqual(response.json()["code"], "csrf_failed")
        self.assertEqual(Feedback.objects.count(), 0)

    def test_invalid_json_without_csrf_still_403(self):
        """順序：method → CSRF → JSON；壞 JSON 但無 CSRF 不得回 400。"""
        response = Client(enforce_csrf_checks=True).post(
            FEEDBACK_URL,
            data="{not json",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "csrf_failed")

    def test_only_post_is_allowed(self):
        client = self.csrf_client()
        response = client.get(FEEDBACK_URL)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json()["code"], "method_not_allowed")

    def test_invalid_json_body(self):
        client = self.csrf_client()
        response = client.post(
            FEEDBACK_URL,
            data="{not json",
            content_type="application/json",
            HTTP_X_CSRFTOKEN=self.csrf_header_token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "invalid_json")
