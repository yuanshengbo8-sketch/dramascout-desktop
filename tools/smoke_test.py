"""冒烟测试：发版前跑一遍，确认最基本的东西没坏。用临时数据，不碰真实数据，也不连剧探网站。

    python tools/smoke_test.py

它不是完整的测试，只回答一个问题：「全新安装的人打开程序，主要功能能不能用？」
"""
import functools
import http.server
import json
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _demo  # noqa: E402

PORT = 8796 + 30   # 和正式端口错开，免得撞上正在用的程序
data = _demo.use_temp_data("smoke-")
fails = []


def check(name, ok, detail=""):
    print(("  通过  " if ok else "  没过  ") + name + (f"  （{detail}）" if detail and not ok else ""))
    if not ok:
        fails.append(name)


def raw(path, body=None, origin=None):
    h = {"Content-Type": "application/json"}
    if origin:
        h["Origin"] = origin
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", headers=h,
                                 data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, "", e.read()


# 测试时不自动连剧探网站；假装 GitHub 上有一个很新的版本，看提醒会不会出来
(data / "settings.json").write_text(json.dumps({"auto_sync": False}), encoding="utf-8")
(data / "update_check.json").write_text(json.dumps({"latest": "99.0.0", "checked_at": time.time(), "error": "",
                                                    "url": "", "notes": "测试用"}), encoding="utf-8")

bundled = json.loads((_demo.ROOT / "app" / "site" / "data" / "dramas.json").read_text(encoding="utf-8"))
first = bundled["dramas"][0]
N = len(bundled["dramas"])

with _demo.Server(PORT, data):
    st = _demo.call(PORT, "/api/state")
    check("程序能启动，状态接口有版本号", bool(st.get("version")))
    check("用的是自带的资料，剧的数量对", st["data"]["source"] == "bundled" and st["data"]["count"] == N, str(st["data"]))
    check("有新版本时会提示", st["update"]["newer"] is True)

    code, ctype, body = raw("/")
    html = body.decode("utf-8")
    check("首页打得开", code == 200 and "text/html" in ctype)
    check("首页加上了电脑版脚本，且在网站脚本前面",
          "/_desktop/desktop.js" in html and html.index("/_desktop/desktop.js") < html.index("assets/app.js"))
    check("网页里写上了网站仓库地址", 'content="yuanshengbo8-sketch/dramascout"' in html)
    for p in ("/assets/app.js", "/assets/style.css", "/_desktop/desktop.js", "/_desktop/desktop.css", "/data/dramas.json"):
        code, _, b = raw(p)
        check(f"{p} 能打开", code == 200 and len(b) > 100, str(code))
    if first.get("cover"):
        code, ctype, _ = raw("/" + first["cover"])
        check("封面图能打开", code == 200 and ctype.startswith("image/"), f"{code} {ctype}")
    check("路径跑不到程序文件夹外面去", raw("/../app/config.py")[0] == 404 and raw("/assets/../../config.py")[0] == 404)

    _demo.call(PORT, "/api/mine", {"dramascout:follow": '["a","b"]'})
    check("追剧清单存得进本机", _demo.call(PORT, "/api/mine").get("dramascout:follow") == '["a","b"]')
    check("别的网站不能改追剧清单",
          raw("/api/mine", {"x": "1"}, origin="https://evil.example.com")[0] == 403 and "x" not in _demo.call(PORT, "/api/mine"))
    diag_text = _demo.call(PORT, "/api/diagnostics")["text"]
    check("诊断信息里有版本，没有追剧内容", st["version"] in diag_text and '["a","b"]' not in diag_text)
    _demo.call(PORT, "/api/settings", {"auto_sync": False, "nonsense": 1})
    check("不认识的设置项不会被写进去", "nonsense" not in _demo.call(PORT, "/api/state")["settings"])

with _demo.Server(PORT, data):
    check("重新打开后追剧清单还在", _demo.call(PORT, "/api/mine").get("dramascout:follow") == '["a","b"]')

# ---- 资料更新：用一个本地假网站代替剧探网站，里面多一部剧、换个日期 ----
site = Path(tempfile.mkdtemp(prefix="fake-site-"))
shutil.copytree(_demo.ROOT / "app" / "site", site, dirs_exist_ok=True)
newer = json.loads(json.dumps(bundled))
newer["updated"] = "2099-01-01"
extra = dict(first, id="smoke-new-drama", title="冒烟测试新剧", cover="assets/covers/smoke-new-drama.jpg")
newer["dramas"].append(extra)
(site / "data" / "dramas.json").write_text(json.dumps(newer, ensure_ascii=False), encoding="utf-8")
shutil.copy(site / first["cover"], site / extra["cover"])


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}/"

from app import sync  # noqa: E402  （数据文件夹已经指到临时文件夹）
r = sync.run(base)
check("能从网站下载更新的资料", r["source"] == "downloaded" and r["count"] == N + 1, str(r))
check("只下载缺的封面", (sync.CACHE / extra["cover"]).is_file() and len(list((sync.CACHE / "assets" / "covers").glob("*"))) == 1)
check("更新结果说清了新增几部", "新增 1 部" in r["message"], r["message"])

(site / "data" / "dramas.json").write_text("{坏掉的文件", encoding="utf-8")
r = sync.run(base)
check("网站上的资料坏了，不会把手头的弄坏", r["count"] == N + 1 and bool(r["error"]), str(r))
srv.shutdown()
srv.server_close()
r = sync.run(base)
check("连不上网站时继续用手头的资料，并说明原因", r["count"] == N + 1 and "连不上" in r["error"], str(r))

# 装了新版程序：自带的那份比以前下载的还新（日期一样）→ 用自带的，并且马上要再更新
same = json.loads((sync.CACHE / "data" / "dramas.json").read_text(encoding="utf-8"))
keep = (sync.CACHE / "data" / "dramas.json").read_bytes()
same["updated"] = bundled["updated"]
(sync.CACHE / "data" / "dramas.json").write_text(json.dumps(same, ensure_ascii=False), encoding="utf-8")
real_at = sync.bundled_at
sync.bundled_at = lambda: time.time() + 60
check("自带的资料更新时用自带的", sync.active_root() == sync.BUNDLED)
st = sync._state(); st["tried_at"] = 0; sync._save_state(st)
(data / "settings.json").write_text(json.dumps({"auto_sync": True}), encoding="utf-8")
check("这时不等 72 小时就会再更新", sync.due() is True)
(data / "settings.json").write_text(json.dumps({"auto_sync": False}), encoding="utf-8")
sync.bundled_at = lambda: 0.0
check("下载的比自带的晚时用下载的", sync.active_root() == sync.CACHE)
sync.bundled_at = real_at
(sync.CACHE / "data" / "dramas.json").write_bytes(keep)

with _demo.Server(PORT, data):
    check("下载的资料在程序里用上了", _demo.call(PORT, "/api/state")["data"]["count"] == N + 1)
    code, _, b = raw("/data/dramas.json")
    check("网页读到的是新资料", code == 200 and "冒烟测试新剧" in b.decode("utf-8"))
    check("自带的封面照样能打开", raw("/" + first["cover"])[0] == 200)
    r = _demo.call(PORT, "/api/sync/reset", {})
    check("能恢复成自带的资料", r["source"] == "bundled" and r["count"] == N)

shutil.rmtree(site, ignore_errors=True)
shutil.rmtree(data, ignore_errors=True)
print("\n全部通过" if not fails else f"\n有 {len(fails)} 项没过")
sys.exit(1 if fails else 0)
