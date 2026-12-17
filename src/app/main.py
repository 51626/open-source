from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import agent, audit, llm, tools
from .config import DOCS_DIR, ROOT

app = FastAPI(
    title="青杉生活超市 · 开店筹备与运营验收 智能体系统",
    description="只读、留痕、不代签的最小智能体系统（FastAPI + Ollama + 工具调用）",
    version="1.0.0",
)


class QuestionIn(BaseModel):
    question: str


class ConfirmIn(BaseModel):
    task_id: str
    decision: str
    note: str = ""
    confirm_user: str = ""


PACKAGE_DIR = Path(__file__).resolve().parent


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    page = PACKAGE_DIR / "static" / "index.html"
    if page.exists():
        return page.read_text(encoding="utf-8")
    return "<h1>开店筹备与运营验收智能体</h1><p>见 /docs 接口文档</p>"


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "model": llm.ollama_model(),
        "ollama": llm.ollama_available(),
        "mode": "ollama" if llm.ollama_available() else "rule",
        "tasks": len(tools.all_tasks()),
    }


@app.get("/api/tasks")
def tasks(status: str | None = None, category: str | None = None) -> dict:
    return {"tasks": tools.list_tasks(status=status, category=category)}


@app.get("/api/tasks/{task_id}")
def task_detail(task_id: str) -> dict:
    t = tools.get_task(task_id)
    if not t:
        raise HTTPException(404, f"任务不存在：{task_id}")
    return {"task": t, "check": tools.check_completion(task_id)}


@app.get("/api/dependencies")
def dependencies(as_of: str | None = Query(default=None)) -> dict:
    return tools.dependency_report(as_of)


@app.get("/api/check/{task_id}")
def check(task_id: str) -> dict:
    if not tools.get_task(task_id):
        raise HTTPException(404, f"任务不存在：{task_id}")
    return tools.check_completion(task_id)


@app.get("/api/check")
def check_all() -> dict:
    return {"checks": tools.batch_check()}


@app.post("/api/agent")
def ask(payload: QuestionIn) -> dict:
    trace_id = audit.new_trace_id()
    result = agent.run_agent(payload.question, trace_id)
    audit.log(
        {
            "trace_id": trace_id,
            "type": "agent",
            "question": payload.question[:500],
            "intent": result["intent"],
            "mode": result["mode"],
            "answer": result["answer"][:2000],
            "pending": result["pending"],
            "tool_trace": result["tool_trace"],
        }
    )
    return result


@app.post("/api/confirmations")
def submit_confirmation(payload: ConfirmIn, x_confirm_user: str | None = Header(default=None)) -> dict:
    user = payload.confirm_user or x_confirm_user or "未登记"
    if not payload.task_id.startswith("T-"):
        raise HTTPException(400, "task_id 需为任务编号，如 T-004")
    rec = audit.add_confirmation(payload.task_id, payload.decision, payload.note, user)
    audit.log({"trace_id": audit.new_trace_id(), "type": "confirmation", "task_id": payload.task_id, "decision": payload.decision, "confirm_user": user})
    return rec


@app.get("/api/confirmations")
def list_confirmations(limit: int = 100) -> dict:
    return {"confirmations": audit.confirmations(limit)}


@app.get("/api/audit")
def audit_view(limit: int = 50) -> dict:
    return {"audit": audit.audit_log(limit)}


@app.get("/api/audit/{trace_id}")
def audit_trace(trace_id: str) -> dict:
    rows = audit.audit_by_trace(trace_id)
    if not rows:
        raise HTTPException(404, "未找到该 trace_id")
    return {"trace_id": trace_id, "records": rows}


@app.get("/api/graph")
def graph_run(question: str = Query(default="帮我体检一下全部任务")) -> dict:
    """六框架实践 · LangGraph 编排（可选端点）。

    惰性导入，未安装 langgraph 时返回 503 并说明，不影响其余接口。
    """
    try:
        from . import graph
    except ImportError as e:
        raise HTTPException(503, f"未安装 langgraph，请 pip install langgraph；详情：{e}")
    return graph.run(question)
