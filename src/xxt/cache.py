"""极简磁盘缓存（课程上下文 enc 之类短期有效的东西）。"""

from __future__ import annotations

import json
import time

from . import config


def _path():
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return config.CACHE_DIR / "cache.json"


def _read() -> dict:
    try:
        return json.loads(_path().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _write(data: dict) -> None:
    try:
        _path().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def get(namespace: str, key: str, ttl: float) -> dict | None:
    node = _read().get(namespace, {}).get(key)
    if not node:
        return None
    if time.time() - node.get("_ts", 0) > ttl:
        return None
    return node.get("_value")


def set(namespace: str, key: str, value: dict) -> None:  # noqa: A001
    data = _read()
    data.setdefault(namespace, {})[key] = {"_ts": time.time(), "_value": value}
    _write(data)


def clear() -> None:
    try:
        _path().unlink()
    except FileNotFoundError:
        pass
