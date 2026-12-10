"""本机网页服务：只监听 127.0.0.1。

网页本身就是剧探网站（app/site，或从网站下载的更新版 data/site），
另外加一小段电脑版专用的脚本（static/desktop.js）：资料更新、新版本提醒、把追剧清单存到本机。
"""
import json
import mimetypes
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__, config, diag, store, sync, update

STATIC = Path(__file__).resolve().parent / "static"
SITE_REPO = "yuanshengbo8-sketch/dramascout"
INJECT = ('<link rel="stylesheet" href="/_desktop/desktop.css">\n'
          '<script src="/_desktop/desktop.js"></script>\n')
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("text/javascript", ".js")


def page_html() -> bytes:
    """剧探首页，加上电脑版脚本；仓库地址写进去，网页里「提交新剧」等链接才指得对。"""
    f = sync.find_file("index.html")
    html = f.read_text(encoding="utf-8")
    html = html.replace('<meta name="repo" content="">', f'<meta name="repo" content="{SITE_REPO}">')
    i = html.find('<script src="assets/app.js"')
    html = html[:i] + INJECT + html[i:] if i >= 0 else html.replace("</head>", INJECT + "</head>")
    return html.encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body: bytes, ctype: str, cache="no-cache", code=200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, code=200):
        self._send(json.dumps(data, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8", "no-store", code)

    def _err(self, msg, code=400):
        self._json({"error": msg}, code)

    def _body(self, limit=store.MAX_BYTES + 4096):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            return None
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def _file(self, f: Path, cache="no-cache"):
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self._send(f.read_bytes(), ctype, cache)

    def _local_only(self):
        # 别的网站不能借用户的浏览器来调用这里的接口
        origin = self.headers.get("Origin")
        if origin and urllib.parse.urlparse(origin).hostname not in ("127.0.0.1", "localhost"):
            self._err("forbidden", 403)
            return False
        return True

    def _safely(self, fn):
        try:
            fn()
        except (BrokenPipeError, ConnectionError):
            pass
        except Exception as e:
            diag.log_error(self.path.split("?")[0], e)
            try:
                self._err("程序出了点问题。点左下角「电脑版」里的「复制诊断信息」发给作者", 500)
            except Exception:
                pass

    def do_GET(self):
        self._safely(self._get)

    def do_POST(self):
        self._safely(self._post)

    def _get(self):
        u = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(u.path)
        if path in ("/", "/index.html"):
            return self._send(page_html(), "text/html; charset=utf-8")
        if path.startswith("/_desktop/"):
            f = (STATIC / path[len("/_desktop/"):]).resolve()
            if STATIC in f.parents and f.is_file():
                return self._file(f)
            return self._err("not found", 404)
        if path == "/api/state":
            update.maybe_check()
            sync.run_in_background()   # 到了 72 小时就在后台更新资料
            return self._json({"version": __version__, "data": sync.status(), "mine": store.stats(),
                               "settings": config.public(config.load()), "update": update.status()})
        if path == "/api/mine":
            return self._json(store.load())
        if path == "/api/diagnostics":
            return self._json({"text": diag.report()})
        if path == "/feed.xml":   # RSS 用网站上的那份，里面的链接才是能分享的网址
            self.send_response(302)
            self.send_header("Location", sync.LIVE + "feed.xml")
            self.end_headers()
            return
        f = sync.find_file(path)
        if f:
            return self._file(f, "max-age=86400" if path.startswith("/assets/covers/") else "no-cache")
        return self._err("not found", 404)

    def _post(self):
        if not self._local_only():
            return
        path = urllib.parse.urlparse(self.path).path
        b = self._body()
        if b is None:
            return self._err("内容太多了")
        if path == "/api/mine":
            try:
                store.save(b)
            except ValueError as e:
                return self._err(str(e))
            return self._json({"ok": True})
        if path == "/api/sync":
            sync.run_in_background(force=True)
            time.sleep(0.2)
            return self._json(sync.status())
        if path == "/api/sync/reset":
            sync.reset_cache()
            diag.log("恢复成程序自带的资料")
            return self._json(sync.status())
        if path == "/api/settings":
            return self._json(config.public(config.save(b)))
        if path == "/api/update/check":
            return self._json(update.check(force=True))
        return self._err("not found", 404)


def _keep_syncing():
    """程序一直开着（没打开网页）时，也每小时看一下是不是到了该更新的时候。"""
    while True:
        time.sleep(3600)
        try:
            sync.run_in_background()
        except Exception as e:
            diag.log_error("定时更新", e)


def serve(port=8796, open_browser=True):
    srv = None
    for p in range(port, port + 20):  # 端口被占用就往后找一个
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if srv is None:
        raise SystemExit("找不到可用端口")
    url = f"http://127.0.0.1:{port}/"
    print("=" * 56)
    print(f"  剧探 电脑版 v{__version__} 已启动")
    print(f"  在浏览器打开：{url}")
    print("  关闭这个窗口即可退出程序")
    print("=" * 56, flush=True)
    diag.log(f"启动 v{__version__}，端口 {port}，资料 {sync.status()['count']} 部")
    update.check_in_background()
    sync.run_in_background()
    threading.Thread(target=_keep_syncing, daemon=True).start()
    if open_browser:
        import webbrowser
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
