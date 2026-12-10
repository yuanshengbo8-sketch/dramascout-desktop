"""路径和设置。所有用户数据都在 data 文件夹里，程序文件和数据分开，升级时只换程序文件。"""
import json
import os
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 测试、截图、演示时用环境变量指到别的文件夹，绝不碰用户真实的数据
DATA = Path(os.environ.get("DRAMA_SCOUT_DATA") or ROOT / "data")
SETTINGS_PATH = DATA / "settings.json"
DATA.mkdir(parents=True, exist_ok=True)

DEFAULTS = {
    "check_update": True,     # 启动时去 GitHub 看看电脑版有没有新版本（只问版本号，不上传任何东西）
    "auto_sync": True,        # 每 72 小时自动从剧探网站下载最新的剧集资料
    "welcome_done": False,    # 第一次打开时的说明已经关掉
}
# 含密码、Key 的设置项写在这里：发给网页时只说「有没有填」，不把内容发出去
SECRET_FIELDS = ()

_lock = threading.Lock()


def _read():
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    return s


def load() -> dict:
    with _lock:
        return _read()


def save(patch: dict) -> dict:
    with _lock:
        s = _read()
        for k, v in patch.items():
            if k in DEFAULTS:
                s[k] = v
        tmp = SETTINGS_PATH.with_suffix(".tmp")  # 先写临时文件再替换，断电也不会留下半个文件
        tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, SETTINGS_PATH)
        return s


def public(s: dict) -> dict:
    out = dict(s)
    for f in SECRET_FIELDS:
        out[f + "_set"] = bool(out.pop(f, ""))
    out["secret_fields"] = list(SECRET_FIELDS)
    return out
