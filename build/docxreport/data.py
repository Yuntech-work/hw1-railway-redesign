# -*- coding: utf-8 -*-
"""讀取作業二的可追溯資料：凍結統計檔、互訪紀錄表、佐證截圖清單。

本模組只讀不寫，所有數字都來自 build/hw2_stats.json 與 docs/HW2_VISIT_LOG.md，
報告文字再從這裡取用，避免簡報、文件、書面版三份數字各說各話。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATS_PATH = ROOT / "build" / "hw2_stats.json"
LOG_PATH = ROOT / "docs" / "HW2_VISIT_LOG.md"
EVIDENCE = ROOT / "evidence"
ASSETS = ROOT / "assets" / "hw2"
PROJ_ASSETS = ROOT / "build" / "proj_assets"

SHOT_LABELS = {
    "01-home": "首頁",
    "02-op-search": "搜尋／查詢操作",
    "02-op-filter": "篩選操作",
    "02-op-form": "表單試算操作",
    "02-op-quickpick": "快速選茶操作",
    "02-op-list": "品項列表",
    "02-op-empty": "空結果狀態",
    "03-op-empty": "空結果狀態",
    "03-op-filter": "套用篩選後結果",
    "03-op-list": "全品項列表",
    "03-op-search": "搜尋頁結果",
    "02-op-terms": "服務條款公開頁",
    "03-op-terms": "服務條款公開頁",
    "03-op-settings": "設定選單",
    "04-feedback": "回饋送出成功",
    "04-feedback-done": "回饋完成畫面",
    "02-op-publications": "學術論著搜尋",
    "03-op-chart": "圖表切換",
    "05-home-b": "首頁（第二位操作者）",
    "06-op-projects": "主持計畫搜尋",
    "07-op-filter": "篩選操作（第二位操作者）",
    "08-feedback-b": "回饋送出成功（第二位操作者）",
}


def shot_label(path) -> str:
    stem = Path(path).stem
    return SHOT_LABELS.get(stem, stem)


def _md_tables(text: str):
    """把 Markdown 的 ## 小節標題 → 表格（header, rows）解析出來。"""
    lines = text.splitlines()
    tables = {}
    heading = None
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("## "):
            heading = line[3:].strip()
        if line.startswith("|") and heading:
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            rows = []
            for raw in block:
                cells = [c.strip() for c in raw.strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c):
                    continue
                rows.append(cells)
            if len(rows) >= 2:
                tables[heading] = {"header": rows[0], "rows": rows[1:]}
            continue
        i += 1
    return tables


def _as_dicts(table):
    header = table["header"]
    out = []
    for row in table["rows"]:
        row = row + [""] * (len(header) - len(row))
        out.append(dict(zip(header, row)))
    return out


class ReportData:
    def __init__(self):
        self.stats = json.loads(STATS_PATH.read_text(encoding="utf-8"))
        s = self.stats
        self.meta = s["meta"]
        self.kpi = s["kpi"]
        self.fig1 = s["fig1_daily"]
        self.fig2 = s["fig2_event_types"]
        self.fig3_pages = s["fig3_pages"]
        self.fig4 = s["fig4_duration"]
        self.fig5 = s["fig5_feedback"]
        self.nav = s["fig3_nav_targets"]
        self.rules = s["rules_summary"]
        self.cross = s["cross_tab"]
        self.feedback_texts = s["feedback_texts"]
        self.sql_notes = s["sql_notes"]

        log = _md_tables(LOG_PATH.read_text(encoding="utf-8"))
        self.visit = _as_dicts(self._pick(log, "表 A-1"))
        self.exceptions = _as_dicts(self._pick(log, "表 A-2"))
        self.example = _as_dicts(self._pick(log, "表 B-1"))

        self.groups = []
        for row in self.visit:
            shots = [shot for shot in row["佐證截圖檔名"].split("、") if shot.strip()]
            folder = Path(shots[0]).parts[2] if shots and len(Path(shots[0]).parts) > 2 else ""
            files = sorted((EVIDENCE / "visit" / folder).glob("*.png")) if folder else []
            self.groups.append({
                "row": row,
                "folder": folder,
                "files": files,
                "group": row["互訪組別"].replace(" ", ""),
                "site": row["網站名稱"],
            })
        self.example_shots = sorted((EVIDENCE / "example-site").glob("*.png"))

        # 交叉表：頁面 × 事件
        self.cross_rows = {r["page_id"]: r for r in self.cross["rows"]}

    @staticmethod
    def _pick(tables, key):
        for heading, table in tables.items():
            if key in heading:
                return table
        raise KeyError(key)

    # ---- 數字格式 ----
    def num(self, value):
        return f"{int(value):,}"

    def dec(self, value, digits=1):
        return f"{value:.{digits}f}"

    def pct(self, value, digits=1):
        return f"{value:.{digits}f}%"

    # ---- 常用事實 ----
    @property
    def capture_label(self):
        return self.meta["generated_at_label"]

    @property
    def phase_label(self):
        return self.meta["phase_label"]

    @property
    def date_label(self):
        return self.meta["date_range"]["label"]

    @property
    def phase_dist(self):
        return self.meta["phase_distribution"]

    def page_count(self, pid):
        return self.cross_rows.get(pid, {}).get("total", 0)
