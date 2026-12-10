"""网页文件和剧集资料：程序自带一份（app/site），联网时从剧探网站下载最新的一份存到 data/site。

谁新就用谁：比较 dramas.json 里的 updated 日期，相同时用下载的那份。
下载只读剧探网站上公开的文件，不上传任何东西。网站连不上时安静地继续用手头这份。
"""
import json
import os
import re
import shutil
import threading
import time
import urllib.request
from pathlib import Path

from . import __version__, config, diag

LIVE = "https://yuanshengbo8-sketch.github.io/dramascout/"
BUNDLED = Path(__file__).resolve().parent / "site"
CACHE = config.DATA / "site"
COVERS = "assets/covers/"
COVER_RE = re.compile(r"^assets/covers/[\w.-]+\.(jpe?g|png|webp)$", re.I)
# 网站上除了封面以外需要的文件；dramas.json 最后写，写完才算这一份完整
SITE_FILES = ["index.html", "assets/app.js", "assets/style.css", "assets/logo.svg"]
DATA_FILE = "data/dramas.json"
INTERVAL = 72 * 3600              # 每 72 小时自动更新一次，和网站一样
RETRY_AFTER_FAIL = 3 * 3600
STATE_PATH = config.DATA / "sync.json"

_lock = threading.Lock()
_running = False
_progress = ""


class SyncError(Exception):
    pass


def _read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None


def _info(d):
    if not isinstance(d, dict) or not isinstance(d.get("dramas"), list):
        return None
    return {"updated": str(d.get("updated") or ""), "count": len(d["dramas"])}


def check_data(raw: bytes) -> dict:
    """下载来的 dramas.json 像不像样：能解析、有剧、每部有 id 和剧名、封面路径正常。"""
    try:
        d = json.loads(raw.decode("utf-8"))
    except Exception:
        raise SyncError("下载到的资料读不出来")
    info = _info(d)
    if not info or info["count"] < 1:
        raise SyncError("下载到的资料里没有剧")
    for x in d["dramas"]:
        if not isinstance(x, dict) or not x.get("id") or not x.get("title"):
            raise SyncError("下载到的资料格式不对")
        c = x.get("cover") or ""
        if c and not COVER_RE.match(c):
            x["cover"] = ""
    return d


def active_root() -> Path:
    """现在用哪一份：下载的那份完整且不比自带的旧，就用下载的。"""
    cached, bundled = _info(_read_json(CACHE / DATA_FILE)), _info(_read_json(BUNDLED / DATA_FILE))
    if cached and all((CACHE / f).is_file() for f in SITE_FILES):
        if not bundled or cached["updated"] > bundled["updated"]:
            return CACHE
        # 日期一样时看哪份拿得晚：装了新版程序后，自带的那份可能比以前下载的还新（网站改了页面但日期没变）
        if cached["updated"] == bundled["updated"] and float(_state().get("synced_at") or 0) >= bundled_at():
            return CACHE
    return BUNDLED


def bundled_at() -> float:
    """自带的那份是什么时候从网站取的（tools/fetch_site.py 写的）。"""
    try:
        return float((_read_json(BUNDLED / "stamp.json") or {}).get("fetched_at") or 0)
    except (TypeError, ValueError):
        return 0.0


def find_file(rel: str):
    """网页要的文件在哪：先找正在用的那份，没有再找另一份（封面两边都可能有）。"""
    rel = rel.lstrip("/")
    if not rel or ".." in rel.split("/"):
        return None
    first = active_root()
    for root in (first, BUNDLED if first == CACHE else CACHE):
        f = (root / rel).resolve()
        if root.resolve() in f.parents and f.is_file():
            return f
    return None


def _state():
    return _read_json(STATE_PATH) or {}


def _save_state(s):
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def _get(url, timeout=20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": f"DramaScout-Desktop/{__version__}",
                                               "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _write(rel, body):
    f = CACHE / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_bytes(body)
    os.replace(tmp, f)   # 先写临时文件再替换，断电也不会留下半个文件


def run(base=LIVE):
    """真正去下载一次（会联网，放在后台线程里调用）。"""
    global _running, _progress
    with _lock:
        if _running:
            return status()
        _running = True
    t0 = time.time()
    try:
        _progress = "正在下载剧集资料…"
        raw = _get(base + DATA_FILE + f"?t={int(t0)}")
        d = check_data(raw)
        new_info = _info(d)
        before = _info(_read_json(active_root() / DATA_FILE)) or {"count": 0, "updated": ""}
        files = {f: _get(base + f + f"?t={int(t0)}") for f in SITE_FILES}
        if b"assets/app.js" not in files["index.html"]:
            raise SyncError("下载到的网页不完整")
        covers = sorted({x["cover"] for x in d["dramas"] if x.get("cover")})
        missing = [c for c in covers if not find_file(c)]
        failed = 0
        for i, c in enumerate(missing, 1):
            _progress = f"正在下载封面 {i}/{len(missing)}"
            try:
                _write(c, _get(base + c))
            except Exception:
                failed += 1
        for f, body in files.items():
            _write(f, body)
        _write(DATA_FILE, json.dumps(d, ensure_ascii=False).encode("utf-8"))
        added = max(0, new_info["count"] - before["count"])
        msg = f"更新好了：共 {new_info['count']} 部" + (f"，新增 {added} 部" if added else "，没有新剧")
        if failed:
            msg += f"（{failed} 张封面没下载下来，下次再补）"
        _save_state({"synced_at": time.time(), "tried_at": time.time(), "ok": True, "message": msg, "error": ""})
        diag.log(f"资料更新：{new_info}，新下载封面 {len(missing) - failed}，失败 {failed}，用时 {time.time() - t0:.0f} 秒")
    except Exception as e:
        err = str(e) if isinstance(e, SyncError) else "连不上剧探网站，等网络好了会自动再试"
        _save_state({**_state(), "tried_at": time.time(), "ok": False, "error": err})
        diag.log(f"资料更新失败：{type(e).__name__}: {str(e)[:200]}")
    finally:
        _progress = ""
        with _lock:
            _running = False
    return status()


def run_in_background(force=False):
    if not force and not due():
        return False
    threading.Thread(target=run, daemon=True).start()
    return True


def due() -> bool:
    if not config.load().get("auto_sync", True) or _running:
        return False
    s, now = _state(), time.time()
    if active_root() == BUNDLED and CACHE.exists() and now - float(s.get("tried_at") or 0) >= 600:
        return True   # 下载的那份已经比自带的旧了（刚升级过程序），不等 72 小时，马上再取一次
    if now - float(s.get("synced_at") or 0) < INTERVAL:
        return False
    return now - float(s.get("tried_at") or 0) >= RETRY_AFTER_FAIL


def status() -> dict:
    root = active_root()
    info = _info(_read_json(root / DATA_FILE)) or {"updated": "", "count": 0}
    s = _state()
    synced = float(s.get("synced_at") or 0)
    return {
        **info,
        "source": "downloaded" if root == CACHE else "bundled",
        "synced_at": synced,
        "next_at": synced + INTERVAL if synced else 0,
        "running": _running,
        "progress": _progress,
        "message": s.get("message") or "",
        "error": "" if s.get("ok", True) else (s.get("error") or ""),
        "auto": bool(config.load().get("auto_sync", True)),
    }


def reset_cache():
    """删掉下载的那份，回到程序自带的资料（设置里的「恢复自带资料」）。"""
    shutil.rmtree(CACHE, ignore_errors=True)
    try:
        STATE_PATH.unlink()
    except FileNotFoundError:
        pass
