"""以 production 設定（DEBUG=0＋manifest static storage）預檢所有匿名頁是否 500。

本機平常 DEBUG=1 用普通 storage，缺 static 檔不會報錯；這支用 DEBUG=0 跑
Django test client，讓 {% static %} 走 manifest，能提前抓出「線上才會 500」的缺檔。

用法：
  $env:DEBUG='0'; .venv\\Scripts\\python.exe scripts\\prod_render_check.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.test import Client  # noqa: E402

PATHS = [
    "/",
    "/search/",
    "/search/results/",
    "/compare/?ids=1,2",
    "/fares/",
    "/status/",
    "/accounts/login/",
    "/accounts/signup/",
    "/analytics/",
    "/analytics/?phase=all",
    "/healthz/",
]

failures = []
print(f"DEBUG={settings.DEBUG}｜staticfiles storage={settings.STORAGES['staticfiles']['BACKEND']}")
client = Client()
for path in PATHS:
    try:
        resp = client.get(path)
    except Exception as exc:  # noqa: BLE001
        failures.append(f"{path} raised {type(exc).__name__}: {exc}")
        print(f"  {path:28s} EXC {type(exc).__name__}: {str(exc)[:120]}")
        continue
    body = resp.content.decode("utf-8", "ignore")
    ok = resp.status_code in (200, 302) and "Missing staticfiles manifest" not in body
    print(f"  {path:28s} status={resp.status_code} ok={ok}")
    if not ok:
        failures.append(f"{path} status={resp.status_code}")

print()
print("RESULT:", "PASS" if not failures else f"FAIL {failures}")
sys.exit(0 if not failures else 1)
