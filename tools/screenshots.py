"""一条命令生成 README 用的全部截图（演示数据，1360x900，浅色 + 一张深色）。

    pip install playwright        # 只有开发的人需要，不写进 requirements.txt
    python tools/screenshots.py

每加一个页面，就在 SHOTS 里加一行。截完一定要自己打开图片看一眼：
很多界面问题（挤在边上、文字重叠、空白太多）只有在放了像样的数据以后才看得出来。
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _demo  # noqa: E402

PORT = 8796 + 31
OUT = _demo.ROOT / "docs" / "screenshots"
# (文件名, 地址, 等哪个元素出现, 浅色还是深色, 截图前在页面里做什么)
SHOTS = [
    ("welcome.png", "#/", "#dsk-welcome[open]", "light", ""),                  # 第一次打开看到的说明
    ("home.png", "#/", "#dsk-btn", "light", "skip"),
    ("hot.png", "#/hot", "#dsk-btn", "light", "skip"),
    ("panel.png", "#/", "#dsk-panel[open]", "light", "skip;panel"),
    ("home-dark.png", "#/", "#dsk-btn", "dark", "skip"),
    ("narrow.png", "#/", "#dsk-btn", "light", "skip;narrow"),
]
JS = {"skip": "document.querySelector('#dsk-go')?.click()",
      "panel": "document.getElementById('dsk-btn').click()"}

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    raise SystemExit("先运行：pip install playwright")

import json  # noqa: E402
demo = _demo.use_temp_data("shots-")
(demo / "settings.json").write_text(json.dumps({"auto_sync": False, "check_update": False}), encoding="utf-8")
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    try:
        browser = p.chromium.launch(channel="msedge" if sys.platform == "win32" else "chrome")
    except Exception:
        browser = p.chromium.launch()  # 没有 Edge / Chrome：先运行 playwright install chromium
    with _demo.Server(PORT, demo):
        for name, hash_, wait_for, scheme, todo in SHOTS:
            size = {"width": 420, "height": 860} if "narrow" in todo else {"width": 1360, "height": 900}
            page = browser.new_page(viewport=size, device_scale_factor=1, color_scheme=scheme)
            page.goto(f"http://127.0.0.1:{PORT}/{hash_}")
            page.wait_for_selector("#dsk-btn, #dsk-welcome[open]")
            page.wait_for_timeout(600)
            for step in todo.split(";"):
                if step in JS:
                    page.evaluate(JS[step])
                    page.wait_for_timeout(300)
            page.wait_for_selector(wait_for)
            page.wait_for_timeout(800)   # 等进场动画播完、封面加载
            page.screenshot(path=str(OUT / name))
            page.close()
            print("截好了", OUT / name)
    browser.close()
