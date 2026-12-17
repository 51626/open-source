"""任务读取、依赖分析、完成口径校验、关键路径。全部为纯函数，无副作用，可离线单测。"""
from __future__ import annotations

from datetime import date
from typing import Iterable

from .config import load_kb, load_tasks

# ---------- 读取 ----------


def all_tasks() -> list[dict]:
    return load_tasks()["tasks"]


def get_task(task_id: str) -> dict | None:
    for t in all_tasks():
        if t["id"] == task_id:
            return t
    return None


def list_tasks(status: str | None = None, category: str | None = None) -> list[dict]:
    out = all_tasks()
    if status:
        out = [t for t in out if t["status"] == status]
    if category:
        out = [t for t in out if t["category"] == category]
    return out


# ---------- 红线 ----------


def _kb() -> dict:
    return load_kb()


def is_safety_critical(task: dict) -> bool:
    if task.get("safety_critical"):
        return True
    kw = [r["keyword"] for r in _kb()["safety_rules"]]
    return any(k in task.get("title", "") for k in kw)


def _has_acceptance_record(task: dict) -> bool:
    """红线任务必须存在「验收记录」且验收时间已登记。"""
    ev = task.get("evidence") or []
    meta = task.get("evidence_meta") or {}
    return ("验收记录" in ev) and bool(meta.get("accepted_at"))


# ---------- 完成口径校验 ----------


def _prev_done(task: dict, index: dict[str, dict]) -> list[str]:
    return [
        dep for dep in task.get("depends_on", [])
        if index.get(dep, {}).get("status") != "已完成"
    ]


def check_completion(task_id: str) -> dict:
    """对单个任务给出「能否标记完成」的判定。

    返回 verdict：
      - 可标记完成：前置完成、证据齐全、非红线缺记录
      - 不得完成：触碰红线或缺前置
      - 需补证据：证据缺失/无验收时间
      - 歧义转人工修复：状态与证据自相矛盾
    """
    tasks = all_tasks()
    index = {t["id"]: t for t in tasks}
    task = index.get(task_id)
    if not task:
        return {"task_id": task_id, "verdict": "未找到任务", "reasons": ["任务编号不存在"], "manual": False}

    reasons: list[str] = []
    manual = False
    blocked = _prev_done(task, index)
    safety = is_safety_critical(task)
    ev = task.get("evidence") or []
    meta = task.get("evidence_meta") or {}
    accepted = bool(meta.get("accepted_at"))

    if blocked:
        reasons.append(f"前序任务未完成：{', '.join(blocked)}")
    if safety and not _has_acceptance_record(task):
        reasons.append("红线任务：缺失验收记录或验收时间未登记，不得标记完成")
    if not ev:
        reasons.append("证据材料为空")
    elif not accepted:
        reasons.append("证据只有上传时间、无验收时间（验收照片只有上传日期）")
    if task["status"] == "已完成" and not ev:
        manual = True

    if safety and not _has_acceptance_record(task):
        verdict, manual = "不得完成", True
    elif blocked:
        verdict = "不得完成"
    elif not ev:
        if task["status"] == "已完成":
            verdict, manual = "歧义转人工修复", True
        else:
            verdict, manual = "需补证据", True
    elif not accepted:
        verdict, manual = "需补证据", True
    else:
        verdict = "可标记完成"

    return {
        "task_id": task_id,
        "title": task["title"],
        "owner": task["owner"],
        "status": task["status"],
        "verdict": verdict,
        "reasons": reasons or ["前置任务已完成，证据与验收时间齐全"],
        "manual": manual,
    }


def batch_check() -> list[dict]:
    """全量校验：把全部任务按判定分组。"""
    return [check_completion(t["id"]) for t in all_tasks()]


# ---------- 依赖与关键路径 ----------

STATUS_DONE = "已完成"


def _deps_of(task: dict) -> list[str]:
    return list(task.get("depends_on", []))


def blocked_tasks(as_of: str | date | None = None) -> list[dict]:
    """返回被阻塞的任务、阻塞链、是否影响开门、风险等级。"""
    tasks = all_tasks()
    index = {t["id"]: t for t in tasks}
    opening = date.fromisoformat(load_tasks()["opening_date"])
    cutoff = date.fromisoformat(as_of) if isinstance(as_of, str) else (as_of or opening)

    def chain(tid: str, seen: list[str] | None = None) -> list[str]:
        """去重后的阻塞链：从任务自身出发，沿未完成前序递归，保持首次出现顺序。"""
        seen = seen if seen is not None else []
        if tid in seen:
            return seen
        seen.append(tid)
        t = index.get(tid)
        if not t or len(seen) > 20:
            return seen
        for d in _deps_of(t):
            if index.get(d, {}).get("status") != STATUS_DONE:
                chain(d, seen)
        return seen

    out = []
    for t in tasks:
        pending = [d for d in _deps_of(t) if index.get(d, {}).get("status") != STATUS_DONE]
        if not pending:
            continue
        due = date.fromisoformat(t["due"])
        delta = (opening - due).days
        # 风险：距离开门 <= 7 天且未完成 -> 高；否则中
        if t["status"] != STATUS_DONE and delta <= 7:
            level = "高"
        else:
            level = "中"
        out.append(
            {
                "task_id": t["id"],
                "title": t["title"],
                "owner": t["owner"],
                "status": t["status"],
                "due": t["due"],
                "pending_deps": pending,
                "blocked_by_chain": chain(t["id"], []),
                "days_to_opening": delta,
                "risk_level": level,
                "affects_opening": bool(t.get("safety_critical") or delta <= 7),
            }
        )
    out.sort(key=lambda x: (x["risk_level"] != "高", x["days_to_opening"]))
    return out


def critical_path() -> dict:
    """最长依赖链（按任务边长=1 计），返回序列与长度。"""
    tasks = all_tasks()
    index = {t["id"]: t for t in tasks}
    memo: dict[str, list[str]] = {}

    def longest(tid: str) -> list[str]:
        if tid in memo:
            return memo[tid]
        t = index.get(tid)
        if not t:
            return []
        best: list[str] = []
        for d in _deps_of(t):
            cand = longest(d)
            if len(cand) > len(best):
                best = cand
        memo[tid] = best + [tid]
        return memo[tid]

    best_seq: list[str] = []
    for t in tasks:
        seq = longest(t["id"])
        if len(seq) > len(best_seq):
            best_seq = seq
    return {
        "sequence": best_seq,
        "tasks": [{"id": s, "title": index[s]["title"]} for s in best_seq],
        "length": len(best_seq),
    }


def safety_overrides() -> list[dict]:
    """红线任务及其当前是否满足验收要求。"""
    out = []
    for t in all_tasks():
        if is_safety_critical(t):
            out.append(
                {
                    "task_id": t["id"],
                    "title": t["title"],
                    "owner": t["owner"],
                    "status": t["status"],
                    "has_acceptance_record": _has_acceptance_record(t),
                    "message": next(
                        (r["message"] for r in _kb()["safety_rules"] if r["keyword"] in t.get("title", "")),
                        "红线任务需验收记录",
                    ),
                }
            )
    return out


def dependency_report(as_of: str | date | None = None) -> dict:
    return {
        "as_of": str(as_of) if as_of else None,
        "opening_date": load_tasks()["opening_date"],
        "blocked": blocked_tasks(as_of),
        "critical_path": critical_path(),
        "safety_overrides": safety_overrides(),
    }
