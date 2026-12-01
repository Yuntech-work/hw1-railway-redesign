"""WS-0 地基閘門：匿名頁 CSRF/page-id meta、路由骨架、migration 狀態。

用法：.venv\\Scripts\\python.exe scripts\\ws0_gate.py
"""
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.test import Client  # noqa: E402

ANON_PATHS = ["/", "/search/", "/search/results/", "/fares/", "/status/", "/compare/?ids=1,2", "/analytics/"]
failures = []

c = Client()
for path in ANON_PATHS:
    resp = c.get(path)
    body = resp.content.decode("utf-8", "ignore")
    has_csrf_meta = 'name="csrf-token"' in body and 'content=""' not in body.split('name="csrf-token"')[1][:30]
    has_page_meta = 'name="page-id"' in body
    has_csrf_cookie = "csrftoken" in resp.cookies
    ok = resp.status_code in (200, 302)
    print(f"{path:28s} status={resp.status_code} csrf_meta={has_csrf_meta} page_meta={has_page_meta} csrf_cookie={has_csrf_cookie}")
    if not ok or (resp.status_code == 200 and not (has_csrf_meta and has_page_meta and has_csrf_cookie)):
        failures.append(path)

resp = c.post("/api/events/", data="{}", content_type="application/json")
print("POST /api/events/   ->", resp.status_code, resp.json() if resp.get("Content-Type", "").startswith("application/json") else "")
resp = c.post("/api/feedback/", data="{}", content_type="application/json")
print("POST /api/feedback/ ->", resp.status_code)
resp = c.get("/analytics/")
print("GET  /analytics/    ->", resp.status_code)

print("\nRESULT:", "PASS" if not failures else f"FAIL {failures}")
sys.exit(0 if not failures else 1)
