"""WS-4 /analytics/ 聚合與視圖測試（寫測試庫，不碰 production 資料）。

樣本設計（見 setUpTestData）：
- 13 筆 real 事件、3 筆 dev、1 筆 acceptance；real 涵蓋 2 個 session。
- page_duration 有效／無效值混合（int、字串、0、負數、非數字、缺 key）。
- 4 筆回饋：home like／home dislike／results like／status like。
"""

import json
from datetime import datetime

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import analytics
from .models import Feedback, Member, UIEvent

ANALYTICS_URL = "/analytics/"


def dt(year, month, day, hour, minute):
    """Asia/Taipei 本地時間（USE_TZ=True）。"""
    return timezone.make_aware(
        datetime(year, month, day, hour, minute),
        timezone.get_current_timezone(),
    )


class AnalyticsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        s1, s2 = "sess-real-1", "sess-real-2"
        s3, s4 = "sess-dev-1", "sess-accept-1"
        cls.s1, cls.s2, cls.s3, cls.s4 = s1, s2, s3, s4

        events = [
            # --- real（2 個 session） ---
            ("e01", s1, "page_view", "home", dt(2026, 12, 1, 9, 0), {}, "real"),
            ("e02", s1, "nav_click", "results", dt(2026, 12, 1, 9, 5), {}, "real"),
            ("e03", s1, "button_click", "home", dt(2026, 12, 1, 9, 6), {}, "real"),
            ("e04", s2, "search", "results", dt(2026, 12, 2, 8, 0), {"keyword_length": 3, "result_count": 5}, "real"),
            ("e05", s2, "filter_change", "results", dt(2026, 12, 2, 8, 10), {"result_count": 2}, "real"),
            ("e06", s1, "page_duration", "home", dt(2026, 12, 1, 9, 10), {"visible_ms": 30000}, "real"),
            ("e07", s2, "page_duration", "results", dt(2026, 12, 2, 8, 20), {"visible_ms": "15000"}, "real"),
            ("e08", s1, "page_duration", "home", dt(2026, 12, 1, 9, 20), {"visible_ms": 10000}, "real"),
            ("e09", s1, "page_duration", "results", dt(2026, 12, 1, 9, 30), {"visible_ms": 0}, "real"),
            ("e10", s2, "page_duration", "results", dt(2026, 12, 2, 8, 30), {"visible_ms": -100}, "real"),
            ("e11", s1, "page_duration", "status", dt(2026, 12, 1, 9, 40), {"visible_ms": "abc"}, "real"),
            ("e12", s2, "page_duration", "fares", dt(2026, 12, 2, 8, 40), {}, "real"),
            ("e13", s1, "page_duration", "profile", dt(2026, 12, 1, 9, 50), {"visible_ms": 7200}, "real"),
            # --- dev（phase=real 必須排除） ---
            ("e14", s3, "page_view", "home", dt(2026, 12, 3, 10, 0), {}, "dev"),
            ("e15", s3, "button_click", "home", dt(2026, 12, 3, 10, 5), {}, "dev"),
            ("e16", s3, "page_duration", "home", dt(2026, 12, 3, 10, 10), {"visible_ms": 200000}, "dev"),
            # --- acceptance ---
            ("e17", s4, "page_view", "search", dt(2026, 12, 4, 11, 0), {}, "acceptance"),
        ]
        for index, (event_id, session, event_type, page_id, occurred, data, phase) in enumerate(events, start=1):
            UIEvent.objects.create(
                event_id=event_id,
                session_id=session,
                seq=index,
                event_type=event_type,
                page_id=page_id,
                occurred_at=occurred,
                ui_version="hw2-v1",
                test_phase=phase,
                data=data,
            )

        Feedback.objects.create(page_id="home", rating="like", comment="首頁導覽清楚，很快找到訂票入口")
        Feedback.objects.create(page_id="home", rating="dislike", comment="找不到票價入口")
        Feedback.objects.create(page_id="results", rating="like", comment="篩選條件好用")
        Feedback.objects.create(page_id="status", rating="like", comment="服務狀態頁資訊足夠")

        cls.staff = Member.objects.create_user(
            username="analytics_staff", password="test-pass-1234", is_staff=True
        )
        cls.member = Member.objects.create_user(
            username="analytics_member", password="test-pass-1234", is_staff=False
        )

    # ------------------------------------------------------------------ 小工具
    def phase_report(self, phase):
        return analytics.build_report(phase)

    def row_map(self, rows, key="page_id"):
        return {row[key]: row for row in rows}

    # -------------------------------------------------------------- 契約常數
    def test_event_type_order_matches_contract(self):
        self.assertEqual(len(analytics.EVENT_TYPE_ORDER), 9)
        self.assertEqual(
            [key for key, _ in analytics.EVENT_TYPE_ORDER],
            [
                "page_view",
                "nav_click",
                "button_click",
                "search",
                "filter_change",
                "chart_change",
                "page_duration",
                "form_invalid",
                "form_validated",
            ],
        )

    def test_page_label_mapping(self):
        self.assertEqual(analytics.page_label("home"), "首頁")
        self.assertEqual(analytics.page_label("carriage"), "選車廂")
        self.assertEqual(analytics.page_label("analytics"), "行為統計")
        self.assertEqual(analytics.page_label("unknown"), "未識別頁面（unknown）")
        self.assertEqual(analytics.page_label("not_in_contract"), "未識別頁面（not_in_contract）")

    def test_parse_visible_ms(self):
        self.assertEqual(analytics.parse_visible_ms(30000), 30000)
        self.assertEqual(analytics.parse_visible_ms("15000"), 15000)
        self.assertEqual(analytics.parse_visible_ms(12.9), 12)
        self.assertIsNone(analytics.parse_visible_ms(0))
        self.assertIsNone(analytics.parse_visible_ms(-5))
        self.assertIsNone(analytics.parse_visible_ms("abc"))
        self.assertIsNone(analytics.parse_visible_ms(True))
        self.assertIsNone(analytics.parse_visible_ms(None))

    def test_normalize_phase_falls_back_to_real(self):
        self.assertEqual(analytics.normalize_phase(""), "real")
        self.assertEqual(analytics.normalize_phase("bogus"), "real")
        self.assertEqual(analytics.normalize_phase("ALL"), "all")
        self.assertEqual(analytics.normalize_phase("dev"), "dev")

    # ------------------------------------------------------------------ KPI
    def test_kpi_numbers(self):
        report = self.phase_report("real")
        kpis = report["kpis"]
        self.assertEqual(kpis["events_total"], 13)
        self.assertEqual(kpis["sessions_total"], 2)
        self.assertEqual(kpis["likes"], 3)
        self.assertEqual(kpis["dislikes"], 1)
        self.assertEqual(kpis["feedback_total"], 4)
        self.assertEqual(kpis["like_rate"], 75.0)

    def test_kpi_feedback_without_data_has_no_rate(self):
        Feedback.objects.all().delete()
        kpis = analytics.build_kpis("real")
        self.assertEqual(kpis["feedback_total"], 0)
        self.assertIsNone(kpis["like_rate"])

    # ----------------------------------------------------------- FIG-1 每日
    def test_daily_trend_grouping(self):
        daily = self.phase_report("real")["daily"]
        self.assertEqual([row["date"] for row in daily["rows"]], ["2026-12-01", "2026-12-02"])
        self.assertEqual([row["label"] for row in daily["rows"]], ["12/01", "12/02"])
        self.assertEqual([row["count"] for row in daily["rows"]], [8, 5])
        self.assertEqual(daily["n"], 13)
        self.assertEqual(daily["day_count"], 2)

    def test_daily_trend_excludes_dev_from_real(self):
        all_daily = self.phase_report("all")["daily"]
        self.assertEqual([row["date"] for row in all_daily["rows"]], ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"])
        self.assertEqual([row["count"] for row in all_daily["rows"]], [8, 5, 3, 1])

    # --------------------------------------------------------- FIG-2 事件類型
    def test_event_type_ranking_has_nine_rows_with_zeros(self):
        ranking = self.phase_report("real")["event_types"]
        self.assertEqual(len(ranking["rows"]), 9)
        counts = {row["event_type"]: row["count"] for row in ranking["rows"]}
        self.assertEqual(counts["page_view"], 1)
        self.assertEqual(counts["nav_click"], 1)
        self.assertEqual(counts["button_click"], 1)
        self.assertEqual(counts["search"], 1)
        self.assertEqual(counts["filter_change"], 1)
        self.assertEqual(counts["page_duration"], 8)
        self.assertEqual(counts["chart_change"], 0)
        self.assertEqual(counts["form_invalid"], 0)
        self.assertEqual(counts["form_validated"], 0)
        self.assertEqual(ranking["n"], 13)
        self.assertEqual(ranking["n"], self.phase_report("real")["kpis"]["events_total"])
        # 固定順序（缺的補 0，不可被排序打亂）
        self.assertEqual([row["event_type"] for row in ranking["rows"]], [key for key, _ in analytics.EVENT_TYPE_ORDER])

    # ---------------------------------------------------------- FIG-3 頁面
    def test_page_ranking(self):
        pages = self.phase_report("real")["pages"]
        counts = {row["page_id"]: row["count"] for row in pages["rows"]}
        self.assertEqual(
            counts,
            {"home": 4, "results": 6, "status": 1, "fares": 1, "profile": 1},
        )
        self.assertEqual(pages["n"], 13)
        self.assertEqual(pages["page_count"], 5)
        self.assertEqual(pages["rows"][0]["page_id"], "results")
        self.assertEqual(pages["rows"][0]["label"], "查詢結果／篩選")
        # 沒有資料的頁面不可補 0（compare／login 等不得出現在排行）
        self.assertNotIn("compare", counts)
        self.assertNotIn("login", counts)

    # --------------------------------------------------- FIG-4 平均可見時間
    def test_average_visible_time_only_valid_values(self):
        durations = self.phase_report("real")["durations"]
        rows = self.row_map(durations["rows"])
        self.assertEqual(set(rows), {"home", "results", "profile"})
        self.assertEqual(rows["home"]["n"], 2)
        self.assertEqual(rows["home"]["avg_seconds"], 20.0)  # (30000+10000)/2/1000
        self.assertEqual(rows["results"]["n"], 1)
        self.assertEqual(rows["results"]["avg_seconds"], 15.0)  # 字串 "15000" 也要算
        self.assertEqual(rows["profile"]["n"], 1)
        self.assertEqual(rows["profile"]["avg_seconds"], 7.2)
        self.assertEqual(durations["valid_n"], 4)
        self.assertEqual(durations["page_count"], 3)
        # 無效值（0／負數／非數字／缺 key）不可被計入，也不可補 0
        self.assertNotIn("status", rows)
        self.assertNotIn("fares", rows)

    def test_average_visible_time_excludes_dev(self):
        real_home = self.row_map(self.phase_report("real")["durations"]["rows"])["home"]
        self.assertEqual(real_home["avg_seconds"], 20.0)  # dev 的 200000ms 不得稀釋 real
        self.assertEqual(real_home["n"], 2)
        dev = self.row_map(self.phase_report("dev")["durations"]["rows"])["home"]
        self.assertEqual(dev["n"], 1)
        self.assertEqual(dev["avg_seconds"], 200.0)

    def test_duration_below_one_second_is_not_empty(self):
        # N1 邊界：平均 40ms＝0.04 秒，不可因四捨五入成 0 就被前端當成 N=0。
        UIEvent.objects.create(
            event_id="e18",
            session_id=self.s1,
            seq=18,
            event_type="page_duration",
            page_id="compare",
            occurred_at=dt(2026, 12, 2, 9, 0),
            ui_version="hw2-v1",
            test_phase="real",
            data={"visible_ms": 40},
        )
        report = self.phase_report("real")
        rows = self.row_map(report["durations"]["rows"])
        self.assertEqual(rows["compare"]["avg_seconds"], 0.04)
        self.assertEqual(rows["compare"]["n"], 1)
        self.assertEqual(report["durations"]["valid_n"], 5)
        self.assertEqual(report["durations"]["page_count"], 4)
        payload = analytics.chart_payload(report)
        idx = payload["durations"]["labels"].index("班次比較")
        self.assertEqual(payload["durations"]["values"][idx], 0.04)
        self.assertEqual(payload["durations"]["n"][idx], 1)
        # 前端 JS 以 n>0 判定：0.04 秒仍是有效資料（不得顯示「尚無資料」）
        self.assertTrue(any(n > 0 for n in payload["durations"]["n"]))

    # ------------------------------------------------------- FIG-5 回饋比較
    def test_feedback_by_page_ratings_and_denominators(self):
        feedback = self.phase_report("real")["feedback"]
        rows = self.row_map(feedback["rows"])
        self.assertEqual(set(rows), {"home", "results", "status"})
        self.assertEqual(rows["home"]["like"], 1)
        self.assertEqual(rows["home"]["dislike"], 1)
        self.assertEqual(rows["home"]["total"], 2)
        self.assertEqual(rows["home"]["like_rate"], 50.0)
        self.assertEqual(rows["results"]["like"], 1)
        self.assertEqual(rows["results"]["dislike"], 0)
        self.assertEqual(rows["results"]["like_rate"], 100.0)
        self.assertEqual(feedback["n"], 4)
        self.assertEqual(feedback["page_count"], 3)
        self.assertFalse(feedback["phase_applied"])
        # 回饋表沒有 test_phase：phase=dev 不會把回饋歸零
        self.assertEqual(self.phase_report("dev")["feedback"]["n"], 4)

    # ------------------------------------------------------------- 資料區間
    def test_event_date_range(self):
        report = self.phase_report("real")
        self.assertEqual(report["event_range"]["start"].isoformat(), "2026-12-01")
        self.assertEqual(report["event_range"]["end"].isoformat(), "2026-12-02")
        self.assertEqual(report["event_range"]["days"], 2)
        self.assertEqual(report["event_range"]["label"], "2026-12-01～2026-12-02（2 天）")

    def test_duration_range_only_counts_valid_rows(self):
        durations = self.phase_report("real")["durations"]
        # 有效值只出現在 12/01（home／profile）與 12/02（results）
        self.assertEqual(durations["range"]["start"].isoformat(), "2026-12-01")
        self.assertEqual(durations["range"]["end"].isoformat(), "2026-12-02")
        self.assertEqual(durations["range"]["days"], 2)

    def test_feedback_range_is_single_day(self):
        report = self.phase_report("real")
        self.assertEqual(report["feedback_range"]["start"], report["feedback_range"]["end"])
        self.assertEqual(report["feedback_range"]["label"], report["feedback_range"]["start"].isoformat() + "（1 天）")

    # --------------------------------------------------------- 規則式摘要
    def test_summary_rules(self):
        report = self.phase_report("real")
        summary = {item["key"]: item for item in report["summary"]}
        self.assertEqual(set(summary), {"top_page", "longest_duration", "like_rate"})

        self.assertIn("查詢結果／篩選", summary["top_page"]["text"])
        self.assertIn("6 筆事件", summary["top_page"]["text"])
        self.assertFalse(summary["top_page"]["insufficient"])

        # home 有效 n=2 < 3 → 保守措辭，不得排名
        self.assertTrue(summary["longest_duration"]["insufficient"])
        self.assertIn("樣本僅 n=2", summary["longest_duration"]["text"])
        self.assertIn("不足以排名", summary["longest_duration"]["text"])

        self.assertIn("75.0%", summary["like_rate"]["text"])
        self.assertIn("3 讚／4 筆回饋", summary["like_rate"]["text"])
        self.assertFalse(summary["like_rate"]["insufficient"])

    def test_summary_without_data_is_conservative(self):
        UIEvent.objects.all().delete()
        Feedback.objects.all().delete()
        report = self.phase_report("real")
        self.assertFalse(report["has_data"])
        text = " ".join(item["text"] for item in report["summary"])
        self.assertIn("尚無", text)
        self.assertNotIn("最多的是", text)

    # ------------------------------------------------------- phase 篩選行為
    def test_phase_filters(self):
        self.assertEqual(self.phase_report("real")["kpis"]["events_total"], 13)
        self.assertEqual(self.phase_report("dev")["kpis"]["events_total"], 3)
        self.assertEqual(self.phase_report("acceptance")["kpis"]["events_total"], 1)
        self.assertEqual(self.phase_report("all")["kpis"]["events_total"], 17)
        # all 才看得到 dev／acceptance 的頁面
        all_pages = self.row_map(self.phase_report("all")["pages"]["rows"])
        self.assertEqual(all_pages["home"]["count"], 7)  # 4 real + 3 dev
        self.assertEqual(all_pages["search"]["count"], 1)  # 只有 e17 的 page_id=search

    # ---------------------------------------------------------- JSON 序列化
    def test_chart_payload_is_json_serializable_and_private(self):
        payload = analytics.chart_payload(self.phase_report("all"))
        raw = json.dumps(payload, ensure_ascii=False)
        self.assertIn('"daily"', raw)
        self.assertEqual(len(payload["eventTypes"]["labels"]), 9)
        self.assertEqual(len(payload["eventTypes"]["values"]), 9)
        for private_key in ("session_id", "event_id", "sessions_total"):
            self.assertNotIn(private_key, raw)
        self.assertIn("首頁", payload["pages"]["labels"])

    # -------------------------------------------------------------- 公開頁面
    def test_public_page_renders_kpi_and_charts(self):
        response = self.client.get(ANALYTICS_URL, {"phase": "all"})
        self.assertEqual(response.status_code, 200)
        body = response.content.decode("utf-8")
        self.assertIn("行為統計分析", body)
        for canvas_id in (
            "dailyEventsChart",
            "eventTypeChart",
            "pageChart",
            "durationChart",
            "feedbackChart",
        ):
            self.assertIn(canvas_id, body)
        self.assertIn('id="analytics-chart-data"', body)
        self.assertIn("事件數 ≠ 人數", body)
        self.assertIn("缺資料不補 0", body)
        self.assertIn("回饋表無 test_phase", body)  # N3：讚／倒讚／按讚率 KPI 註記
        self.assertIn("秒（2 位小數）", body)  # N1：FIG-4 圖說單位
        self.assertIn('data-chart-switch="events_line"', body)  # RV-3 N6-①：chart_change 落點屬性
        self.assertIn('data-chart-switch="events_bar"', body)
        self.assertIn('data-track="chart_analytics"', body)
        self.assertEqual(response["Cache-Control"], "no-store")  # RV-3 N6-④
        # 契約變更（2026-12-01）：/analytics/ 有 page_id，tracker 才會初始化並送 chart_change
        self.assertIn('name="page-id" content="analytics"', body)
        self.assertIn('data-track-enabled="1"', body)
        self.assertIn("樣本 n&lt;3", body)  # 判讀提醒（HTML escape）
        self.assertIn(reverse("railway:analytics"), body)
        # phase chips：預設 real 為 active
        self.assertIn("?phase=all", body)
        self.assertIn('aria-current="true"', body)

    def test_public_page_has_no_identifiers_or_comment_text(self):
        response = self.client.get(ANALYTICS_URL, {"phase": "all"})
        body = response.content.decode("utf-8")
        for comment in (
            "首頁導覽清楚，很快找到訂票入口",
            "找不到票價入口",
            "篩選條件好用",
            "服務狀態頁資訊足夠",
        ):
            self.assertNotIn(comment, body)
        for identifier in ("sess-real-1", "sess-real-2", "sess-dev-1", "sess-accept-1", "e01", "e17"):
            self.assertNotIn(identifier, body)
        # staff 完整區與匯出按鈕不得出現在公開頁
        self.assertNotIn("完整區（僅 staff）", body)
        self.assertNotIn("export=csv", body)
        self.assertNotIn("export=json", body)

    def test_empty_state_renders_without_data(self):
        UIEvent.objects.all().delete()
        Feedback.objects.all().delete()
        response = self.client.get(ANALYTICS_URL)
        self.assertEqual(response.status_code, 200)
        body = response.content.decode("utf-8")
        self.assertIn("尚無資料", body)
        self.assertIn("N=0", body)
        # 空狀態頁面仍要有 canvas（Chart.js 空資料不得讓 JS 壞掉）
        self.assertIn("dailyEventsChart", body)
        self.assertIn('id="analytics-chart-data"', body)

    def test_invalid_phase_falls_back_to_real(self):
        response = self.client.get(ANALYTICS_URL, {"phase": "bogus"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["phase"], "real")
        self.assertEqual(response.context["report"]["kpis"]["events_total"], 13)

    def test_post_not_allowed(self):
        response = self.client.post(ANALYTICS_URL)
        self.assertEqual(response.status_code, 405)

    # -------------------------------------------------------------- 匯出權限
    def test_anonymous_export_is_forbidden(self):
        for fmt in ("csv", "json"):
            response = self.client.get(ANALYTICS_URL, {"export": fmt})
            self.assertEqual(response.status_code, 403, msg=fmt)

    def test_non_staff_member_export_is_forbidden(self):
        self.client.force_login(self.member)
        response = self.client.get(ANALYTICS_URL, {"export": "csv"})
        self.assertEqual(response.status_code, 403)

    def test_staff_csv_export_has_bom_and_rows(self):
        self.client.force_login(self.staff)
        response = self.client.get(ANALYTICS_URL, {"export": "csv", "phase": "all"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"\xef\xbb\xbf"))  # UTF-8 BOM
        text = response.content.decode("utf-8-sig")
        lines = text.strip().splitlines()
        self.assertEqual(lines[0], "created_at,page_id,page_label,rating,rating_label,comment")
        self.assertEqual(len(lines), 5)  # 標題 + 4 筆回饋
        self.assertIn("首頁導覽清楚，很快找到訂票入口", text)
        self.assertIn("home,首頁,like,讚", text)
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_staff_json_export(self):
        self.client.force_login(self.staff)
        response = self.client.get(ANALYTICS_URL, {"export": "json", "phase": "real"})
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content.decode("utf-8"))
        self.assertEqual(payload["phase"], "real")
        self.assertEqual(payload["kpi"]["events_total"], 13)
        self.assertEqual(payload["kpi"]["feedback_total"], 4)
        self.assertEqual(len(payload["feedback"]), 4)
        self.assertEqual(len(payload["event_types"]), 9)
        self.assertEqual(payload["feedback"][0]["page_id"], "status")  # 最新一筆（id 最大）

    def test_staff_unknown_export_format_is_400(self):
        self.client.force_login(self.staff)
        response = self.client.get(ANALYTICS_URL, {"export": "xlsx"})
        self.assertEqual(response.status_code, 400)

    def test_staff_page_shows_feedback_list(self):
        self.client.force_login(self.staff)
        response = self.client.get(ANALYTICS_URL, {"phase": "all"})
        self.assertEqual(response.status_code, 200)
        body = response.content.decode("utf-8")
        self.assertIn("完整區（僅 staff）", body)
        self.assertIn("export=csv", body)
        self.assertIn("export=json", body)
        self.assertIn("首頁導覽清楚，很快找到訂票入口", body)
        self.assertEqual(len(response.context["feedback_rows"]), 4)

    def test_staff_feedback_list_limit(self):
        for index in range(100):
            Feedback.objects.create(page_id="home", rating="like", comment=f"壓力測試意見 {index}")
        self.client.force_login(self.staff)
        response = self.client.get(ANALYTICS_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["feedback_rows"]), 100)
        self.assertEqual(response.context["feedback_list_limit"], 100)
        self.assertEqual(response.context["report"]["kpis"]["feedback_total"], 104)
