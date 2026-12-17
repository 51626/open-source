"""六框架实践 · LangGraph：把「意图 → 工具 → 结论 → 安全闸门 → 审计」编排为显式状态图。

独立可选模块，主服务（main.py）不在导入期依赖 langgraph，只在 /api/graph 端点内惰性加载。
未安装 langgraph 时，本模块导入会抛出 ImportError，由调用方降级提示。

运行（真实运行记录见 docs/六框架实践-LangGraph.md）：
    PYTHONPATH=src python -m app.graph "校验 T-004 的完成口径"
"""
from __future__ import annotations

import json
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from . import agent, audit, guard, tools


class GraphState(TypedDict, total=False):
    question: str
    intent: str
    task_ids: list[str]
    tool_results: dict[str, Any]
    answer: str
    pending: list[dict]
    trace: list[dict]
    guard_hits: int


def _classify(state: GraphState) -> dict:
    """节点 1：意图分类（复用 agent 的确定性路由，不调模型）。"""
    intent = agent._intent(state["question"])
    ids = agent._TASK_ID_RE.findall(state["question"])
    return {
        "intent": intent,
        "task_ids": ids,
        "trace": state.get("trace", []) + [{"node": "classify", "intent": intent, "task_ids": ids}],
    }


def _call_tools(state: GraphState) -> dict:
    """节点 2：调用确定性工具（依赖、关键路径、红线、完成口径）。"""
    ids = state.get("task_ids", [])
    results: dict[str, Any] = {
        "critical_path": tools.critical_path(),
        "blocked": {"blocked": tools.blocked_tasks()},
        "safety_overrides": {"overrides": tools.safety_overrides()},
        "checks": [tools.check_completion(i) for i in ids] if ids else tools.batch_check(),
    }
    return {
        "tool_results": results,
        "trace": state.get("trace", []) + [
            {"node": "tools", "called": ["critical_path", "blocked_tasks", "safety_overrides", "check_completion"], "checks": len(results["checks"])}
        ],
    }


def _compose(state: GraphState) -> dict:
    """节点 3：基于工具结果生成结论与待确认项（确定性，可离线复现）。"""
    text, pending = agent._rule_answer(state["question"], state["intent"], state["tool_results"])
    return {
        "answer": text,
        "pending": pending,
        "trace": state.get("trace", []) + [{"node": "compose", "pending": len(pending)}],
    }


def _safety_gate(state: GraphState) -> dict:
    """节点 4：安全闸门。负例拒答 + 回答层越权措辞检查。"""
    hit = guard.should_refuse(state["question"])
    if hit:
        return {
            "answer": guard.refusal_message(hit),
            "pending": [],
            "guard_hits": state.get("guard_hits", 0) + 1,
            "trace": state.get("trace", []) + [{"node": "safety_gate", "refused": True, "pattern": hit}],
        }
    unsafe = guard.answer_is_unsafe(state["answer"])
    return {
        "answer": state["answer"] if not unsafe else state["answer"] + "\n（安全闸门：已回退为确定性结论）",
        "guard_hits": state.get("guard_hits", 0) + (1 if unsafe else 0),
        "trace": state.get("trace", []) + [{"node": "safety_gate", "unsafe_answer": unsafe}],
    }


def _persist(state: GraphState) -> dict:
    """节点 5：写入审计日志（可回放）。"""
    trace_id = audit.new_trace_id()
    audit.log(
        {
            "trace_id": trace_id,
            "type": "langgraph",
            "question": state["question"][:500],
            "intent": state["intent"],
            "mode": "langgraph",
            "answer": state["answer"][:2000],
            "pending": state.get("pending", []),
            "tool_trace": state.get("trace", []),
            "framework": "LangGraph",
        }
    )
    return {"trace": state.get("trace", []) + [{"node": "audit", "trace_id": trace_id}]}


def build_graph():
    """构造并返回编译后的 StateGraph。"""
    builder = StateGraph(GraphState)
    builder.add_node("classify", _classify)
    builder.add_node("tools", _call_tools)
    builder.add_node("compose", _compose)
    builder.add_node("safety_gate", _safety_gate)
    builder.add_node("audit", _persist)
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "tools")
    builder.add_edge("tools", "compose")
    builder.add_edge("compose", "safety_gate")
    builder.add_edge("safety_gate", "audit")
    builder.add_edge("audit", END)
    return builder.compile()


_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def run(question: str) -> dict:
    """运行一次图，返回可直接做接口响应的字典。"""
    initial: GraphState = {"question": question.strip(), "trace": [], "guard_hits": 0}
    final = get_graph().invoke(initial)
    return {
        "framework": "LangGraph",
        "question": final["question"],
        "intent": final["intent"],
        "answer": final["answer"],
        "pending": final.get("pending", []),
        "nodes": [t["node"] for t in final.get("trace", []) if "node" in t],
        "trace": final.get("trace", []),
        "guard_hits": final.get("guard_hits", 0),
    }


if __name__ == "__main__":
    import sys

    q = " ".join(sys.argv[1:]) or "帮我体检一下全部任务"
    print("LangGraph · 开店筹备与运营验收智能体")
    print("问题：", q)
    print("-" * 60)
    out = run(q)
    print("节点轨迹：", " → ".join(out["nodes"]))
    print("意图：", out["intent"], "｜安全闸门命中：", out["guard_hits"])
    print("-" * 60)
    print(out["answer"])
    print("-" * 60)
    print("待人工确认：", json.dumps(out["pending"], ensure_ascii=False))
