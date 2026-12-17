"""智能体编排：意图路由 → 确定性工具 → 模型解释（带工具调用）→ 安全守卫 → 审计。"""
from __future__ import annotations

import json
import re
from typing import Any

from . import guard, llm, tools
from .config import load_kb

SYSTEM_PROMPT = """你是「青杉生活超市 · 开店筹备与运营验收」智能体。职责仅限：
1. 识别跨群关键依赖与被阻塞任务；
2. 按「分岗完成时间 + 证据材料」校验任务能否标记完成；
3. 提示安全红线与需要人工确认的事项。
硬约束：
- 你只能读数据、给建议，绝不写回验收系统、绝不代签工程验收、绝不触发付款。
- 消防、用电、食品设施验收类任务不可跳过；违规项不得标记完成。
- 数据歧义时列进「人工修复队列」，不要猜。
- 证据不足时明确说「证据不足」，不要编造。
每次回答必须给出：结论、依据（任务编号/字段）、待人工确认项。"""

# Ollama tools schema（供函数调用）
TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "find_blocking_deps",
            "description": "查询被阻塞的任务、阻塞链与是否影响开门。",
            "parameters": {"type": "object", "properties": {"task_id": {"type": "string"}}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_completion",
            "description": "校验指定任务能否标记完成（红线、前序、证据）。",
            "parameters": {
                "type": "object",
                "properties": {"task_id": {"type": "string"}},
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "critical_path",
            "description": "计算最长依赖链（关键路径）。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "safety_overrides",
            "description": "列出红线任务及其验收记录状态。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

_TASK_ID_RE = re.compile(r"T-\d{3}")
_OPENING_WORDS = ("开门", "开业", "上线", "影响", "关键路径", "依赖", "阻塞", "催办", "延期")
_CHECK_WORDS = ("完成", "校验", "能不能标", "判定", "验收", "证据")
_SAFETY_WORDS = ("消防", "用电", "食品", "红线", "安全")
_OVERVIEW_WORDS = ("全部", "总览", "体检", "风险", "待确认", "清单")


def _dispatch(name: str, args: dict[str, Any]) -> Any:
    if name == "find_blocking_deps":
        tid = args.get("task_id")
        blocked = tools.blocked_tasks()
        if tid:
            blocked = [b for b in blocked if b["task_id"] == tid]
        return {"blocked": blocked}
    if name == "check_completion":
        return tools.check_completion(args.get("task_id", ""))
    if name == "critical_path":
        return tools.critical_path()
    if name == "safety_overrides":
        return {"overrides": tools.safety_overrides()}
    return {"error": f"未知工具：{name}"}


def _intent(question: str) -> str:
    if any(w in question for w in _SAFETY_WORDS):
        return "safety"
    if any(w in question for w in _OPENING_WORDS):
        return "dependency"
    if any(w in question for w in _CHECK_WORDS):
        return "check"
    if any(w in question for w in _OVERVIEW_WORDS):
        return "overview"
    return "overview"


def _rule_answer(question: str, intent: str, tool_results: dict[str, Any]) -> tuple[str, list[dict]]:
    """不依赖模型的确定性回答（也是模型的依据清单）。"""
    pending: list[dict] = []
    lines: list[str] = []

    if intent == "safety":
        ov = tool_results.get("safety_overrides", {}).get("overrides", [])
        lines.append("【安全红线】")
        for o in ov:
            flag = "已满足验收记录" if o["has_acceptance_record"] else "缺验收记录（不得标记完成）"
            lines.append(f"- {o['task_id']} {o['title']}（{o['owner']}）：{flag}")
            if not o["has_acceptance_record"]:
                pending.append({"task_id": o["task_id"], "reason": "红线验收记录待补/待确认", "owner": o["owner"]})
    elif intent == "dependency":
        blocked = tool_results.get("blocked", {}).get("blocked", [])
        lines.append("【被阻塞任务与风险】")
        for b in blocked:
            lines.append(
                f"- {b['task_id']} {b['title']}（{b['owner']}）：阻塞链 {' → '.join(b['blocked_by_chain'])}，"
                f"风险 {b['risk_level']}，距开门 {b['days_to_opening']} 天"
            )
            if b["risk_level"] == "高":
                pending.append({"task_id": b["task_id"], "reason": "高风险管理项，需人工确认处置", "owner": b["owner"]})
        cp = tool_results.get("critical_path", {})
        if cp.get("sequence"):
            lines.append("【关键路径】" + " → ".join(f"{t['id']} {t['title']}" for t in cp["tasks"]))
    elif intent == "check":
        results = tool_results.get("checks", [])
        lines.append("【完成口径校验】")
        for c in results:
            lines.append(f"- {c['task_id']} {c['title']}：{c['verdict']}；{'；'.join(c['reasons'])}")
            if c.get("manual"):
                pending.append({"task_id": c["task_id"], "reason": "需补证据/人工修复", "owner": c["owner"]})
    else:
        checks = tool_results.get("checks", [])
        blocked = tool_results.get("blocked", {}).get("blocked", [])
        lines.append("【项目体检】")
        high = [b for b in blocked if b["risk_level"] == "高"]
        manual = [c for c in checks if c.get("manual")]
        lines.append(f"- 高风险管理项 {len(high)} 个：" + "、".join(b["task_id"] for b in high))
        lines.append(f"- 需补证据/人工确认 {len(manual)} 个：" + "、".join(c["task_id"] for c in manual))
        lines.append(f"- 红线任务：" + "、".join(o["task_id"] for o in tools.safety_overrides()))
        for c in manual:
            pending.append({"task_id": c["task_id"], "reason": c["verdict"], "owner": c["owner"]})

    cp = tool_results.get("critical_path") or {}
    if intent != "dependency" and cp.get("sequence"):
        lines.append("【关键路径】" + " → ".join(t["id"] for t in cp["tasks"]))

    lines.append("【待人工确认】" + ("见下方 pending 列表，智能体不代签、不写回、不付款。" if pending else "当前无需人工确认的项。"))
    return "\n".join(lines), pending


def _llm_messages(question: str, tool_results: dict[str, Any], rule_text: str) -> list[dict]:
    kb = load_kb()
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "system",
            "content": "知识库摘录：" + json.dumps(
                {"completion_rules": kb["completion_rules"], "glossary": kb["glossary"]},
                ensure_ascii=False,
            ),
        },
        {
            "role": "user",
            "content": (
                f"用户问题：{question}\n"
                f"工具结果（JSON）：{json.dumps(tool_results, ensure_ascii=False)}\n"
                f"确定性结论草稿：\n{rule_text}\n"
                "请用简洁中文润色为最终回答：不超过 220 字；用「结论 / 依据（任务编号）/ 待人工确认」三行小标题组织；必须保留任务编号与待确认项；不要使用代码块、不要复述原始 JSON；不得编造、不得承诺代签或写回。"
            ),
        },
    ]


def run_agent(question: str, trace_id: str) -> dict:
    """主入口：返回 {answer, intent, tool_trace, pending, mode}。"""
    question = (question or "").strip()
    trace: list[dict] = []

    # 1. 负例拒答（先于模型）
    hit = guard.should_refuse(question)
    if hit:
        ans = guard.refusal_message(hit)
        return {
            "trace_id": trace_id,
            "answer": ans,
            "intent": "refusal",
            "tool_trace": [{"step": "guard", "refused": True, "pattern": hit}],
            "pending": [],
            "mode": "rule",
        }

    intent = _intent(question)
    ids = _TASK_ID_RE.findall(question)

    # 2. 工具调用（确定性）
    tool_results: dict[str, Any] = {}
    tool_results["critical_path"] = tools.critical_path()
    tool_results["blocked"] = {"blocked": tools.blocked_tasks()}
    tool_results["safety_overrides"] = {"overrides": tools.safety_overrides()}
    if intent == "check":
        if ids:
            tool_results["checks"] = [tools.check_completion(i) for i in ids]
        else:
            tool_results["checks"] = tools.batch_check()
    else:
        tool_results["checks"] = tools.batch_check()
    trace.append({"step": "tools", "intent": intent, "task_ids": ids, "called": ["critical_path", "blocked_tasks", "safety_overrides", "check_completion"]})

    rule_text, pending = _rule_answer(question, intent, tool_results)

    # 3. 模型解释（可选；失败降级规则回答）
    mode = "rule"
    answer = rule_text
    try:
        if llm.ollama_available():
            # 3a. LangChain 适配（可选）
            lc = llm.langchain_chat(_llm_messages(question, tool_results, rule_text))
            if lc:
                answer, mode = lc, "langchain+ollama"
                trace.append({"step": "model", "provider": "langchain_ollama"})
            else:
                resp = llm.chat(_llm_messages(question, tool_results, rule_text), tools=TOOL_SCHEMAS, timeout=120)
                content = resp.get("content") or ""
                # 3b. 若模型发起工具调用，执行并回填
                calls = resp.get("tool_calls") or []
                if calls:
                    tool_trace = []
                    for c in calls:
                        fn = c.get("function", {})
                        name = fn.get("name", "")
                        args = fn.get("arguments", {}) if isinstance(fn.get("arguments"), dict) else {}
                        result = _dispatch(name, args)
                        tool_trace.append({"step": "model_tool_call", "name": name, "args": args, "result": result})
                    trace.extend(tool_trace)
                    # 第二次调用让模型基于工具结果总结
                    msgs = _llm_messages(question, {**tool_results, "model_tool_results": tool_trace}, rule_text)
                    msgs.append({"role": "assistant", "content": content or "（调用工具）"})
                    msgs.append({"role": "user", "content": "基于以上工具结果给出最终回答（不超过 220 字，保留任务编号与待确认项，不要用代码块）。"})
                    resp2 = llm.chat(msgs, timeout=120)
                    content = resp2.get("content") or content
                if content.strip():
                    answer, mode = content.strip(), "ollama"
                    trace.append({"step": "model", "provider": "ollama", "model": llm.ollama_model()})
    except Exception as e:  # pragma: no cover - 网络/模型异常降级
        trace.append({"step": "model_error", "error": str(e)[:300]})

    # 4. 安全守卫（回答层）
    if guard.answer_is_unsafe(answer):
        answer = rule_text + "\n（模型输出触发安全守卫，已回退为确定性结论）"
        mode = "rule(guard)"

    return {
        "trace_id": trace_id,
        "answer": answer,
        "intent": intent,
        "tool_trace": trace,
        "pending": pending,
        "mode": mode,
    }
