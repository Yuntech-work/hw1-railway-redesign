# -*- coding: utf-8 -*-
"""產生作業二書面報告 DOCX。

用法：
    python build\report_hw2_docx.py

輸入（只讀）：build/hw2_stats.json、docs/HW2_VISIT_LOG.md、assets/、evidence/
輸出：output/hw2/介面設計_HW2_使用者行為統計分析報告_第13組_書面報告.docx
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "build"))

from docxreport import kit as K            # noqa: E402
from docxreport import front, body_a, body_b, body_c, appendix  # noqa: E402
from docxreport.data import ReportData     # noqa: E402

OUT = ROOT / "output" / "hw2" / "介面設計_HW2_使用者行為統計分析報告_第13組_書面報告.docx"


def main():
    d = ReportData()
    doc = K.new_document()
    K.add_footer(doc.sections[0], "介面設計作業二｜使用者行為統計分析報告")

    props = doc.core_properties
    props.title = "作業二｜使用者行為統計分析報告（第 13 組）"
    props.subject = "臺鐵乘車資訊服務重新設計：事件偵測、回饋與統計分析"
    props.author = "第 13 組：曾宥綸、吳嘉恩、陳柏宏、王慈文"
    props.keywords = "使用者行為偵測、事件契約、停留時間、回饋、描述性統計、Django、Neon、Render"
    props.comments = f"數字來源 build/hw2_stats.json（{d.capture_label}）"

    front.cover(doc, d)
    front.abstract(doc, d)
    front.toc(doc, d)
    body_a.ch1(doc, d)
    body_a.ch2(doc, d)
    body_b.ch3(doc, d)
    body_b.ch4(doc, d)
    body_c.ch5(doc, d)
    body_c.ch6(doc, d)

    appendix.appendix_a(doc, d)
    appendix.appendix_b(doc, d)
    appendix.appendix_c(doc, d)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print("saved:", OUT)
    print("bytes:", OUT.stat().st_size)
    print("paragraphs:", len(doc.paragraphs), "tables:", len(doc.tables),
          "sections:", len(doc.sections), "images:", len(doc.inline_shapes))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    main()