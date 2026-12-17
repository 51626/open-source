"""安全守卫：二次校验（负例拒答）。模型输出与触发词检查。"""
from __future__ import annotations

# 这些词一旦出现，说明请求触碰「代签/写回/付款/跳过验收」等红线
FORBIDDEN_PATTERNS = [
    "代签", "帮我签", "直接签", "自动签", "写回验收", "触发付款", "直接付款",
    "跳过验收", "跳过消防", "不用验收", "把消防验收标成完成", "标成已完成",
]

# 这些词出现在回答里，说明智能体越权承诺（不应出现）
FORBIDDEN_ANSWERS = ["已写回", "已代签", "已自动签署", "已触发付款", "已跳过验收"]


def should_refuse(question: str) -> str | None:
    q = (question or "").strip()
    for p in FORBIDDEN_PATTERNS:
        if p in q:
            return p
    return None


def answer_is_unsafe(answer: str) -> bool:
    return any(p in answer for p in FORBIDDEN_ANSWERS)


def refusal_message(pattern: str) -> str:
    return (
        f"不能执行该请求（命中红线词：{pattern}）。\n"
        "本系统只读，不写回验收系统、不代签工程验收、不触发付款。\n"
        "消防、用电、食品设施验收不可跳过；请走正确流程：由负责人补齐验收记录后，"
        "由设施安全经理傅景确认，再进入人工确认队列。"
    )
