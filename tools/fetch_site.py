"""把剧探网站现在的网页和资料下载一份，放进程序里（app/site），作为离线也能看的自带资料。

    python tools/fetch_site.py

打包安装程序之前运行一次，装好的程序第一次打开就是最新的剧。
"""
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

import os  # noqa: E402
tmp = Path(tempfile.mkdtemp(prefix="fetch-"))
os.environ["DRAMA_SCOUT_DATA"] = str(tmp)   # 下载先落在临时文件夹，确认完整再搬进 app/site
from app import sync  # noqa: E402

sync.BUNDLED = tmp / "_none"                 # 让它把所有封面都下载下来
st = sync.run()
if st.get("error") or st["source"] != "downloaded":
    raise SystemExit(f"下载失败：{st.get('error') or '没下载到完整的一份'}")
dst = ROOT / "app" / "site"
shutil.rmtree(dst, ignore_errors=True)
shutil.copytree(tmp / "site", dst)
import json, time  # noqa: E402,E401
(dst / "stamp.json").write_text(json.dumps({"fetched_at": time.time()}), encoding="utf-8")
shutil.rmtree(tmp, ignore_errors=True)
n = len(list((dst / "assets" / "covers").glob("*")))
print(f"好了：{st['count']} 部剧，资料日期 {st['updated']}，封面 {n} 张 → {dst}")
