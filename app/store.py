"""追剧清单等「我自己的」记录。

网页把它们存在浏览器的 localStorage 里；但 localStorage 跟着端口走，端口一换就看不到了。
所以电脑版把同样的内容在 data/mine.json 里再存一份，打开时先放回浏览器。
"""
import json
import os
import threading

from . import config

PATH = config.DATA / "mine.json"
MAX_BYTES = 2 * 1024 * 1024
_lock = threading.Lock()


def load() -> dict:
    try:
        d = json.loads(PATH.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in d.items()} if isinstance(d, dict) else {}
    except Exception:
        return {}


def save(d) -> dict:
    if not isinstance(d, dict):
        raise ValueError("格式不对")
    d = {str(k)[:200]: str(v) for k, v in d.items() if v is not None}
    body = json.dumps(d, ensure_ascii=False, indent=1)
    if len(body.encode("utf-8")) > MAX_BYTES:
        raise ValueError("内容太多了")
    with _lock:
        tmp = PATH.with_suffix(".tmp")
        tmp.write_text(body, encoding="utf-8")
        os.replace(tmp, PATH)
    return d


def stats() -> dict:
    """只数条数，不看内容（诊断信息里用）。"""
    n = 0
    for v in load().values():
        try:
            x = json.loads(v)
            if isinstance(x, (list, dict)):
                n += len(x)
        except Exception:
            pass
    return {"entries": n}
