"""审计表与人工确认登记：JSONL 追加写，只读查询。"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .config import AUDIT_FILE, CONFIRM_FILE


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _append(path: Path, record: dict) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def _read(path: Path, limit: int = 50) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows[-limit:]


def new_trace_id() -> str:
    return "tr-" + uuid.uuid4().hex[:10]


def log(record: dict) -> dict:
    rec = {"ts": _now(), **record}
    return _append(AUDIT_FILE, rec)


def audit_log(limit: int = 50) -> list[dict]:
    return _read(AUDIT_FILE, limit)


def audit_by_trace(trace_id: str) -> list[dict]:
    return [r for r in _read(AUDIT_FILE, 100000) if r.get("trace_id") == trace_id]


def add_confirmation(task_id: str, decision: str, note: str, confirm_user: str) -> dict:
    rec = {
        "id": "cf-" + uuid.uuid4().hex[:8],
        "ts": _now(),
        "task_id": task_id,
        "decision": decision,
        "note": note,
        "confirm_user": confirm_user or "未登记",
    }
    return _append(CONFIRM_FILE, rec)


def confirmations(limit: int = 100) -> list[dict]:
    return _read(CONFIRM_FILE, limit)
