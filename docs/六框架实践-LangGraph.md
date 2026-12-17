# 六框架实践 · LangGraph（1/6）

> 田志涛 f25015340 · 2026-12-17  
> 课程六框架：LangChain、LangGraph、LlamaIndex、CrewAI、Dify、LiteLLM。本文件记录 **LangGraph** 的个人落地实践，含一段小结与一次运行截图。六框架为**观察项**，不计入「符合」判定。

## 1. 为什么选 LangGraph

本项目的智能体流程是一个有明确边界的固定图：意图分类 → 确定性工具 → 结论生成 → 安全闸门 → 审计，且要求「不可逆动作前设置确定性校验」。`src/app/agent.py` 里原本是纯 Python 的线性调用；用 LangGraph 的 `StateGraph` 把节点和边显式化，能让**编排可检查、节点轨迹可回放**，也更贴合发现报告的 workflow-decomposition 方法。

选它而不是 LangChain 的原因：LangChain 更偏链式封装与模型适配，本项目需要的是**状态 + 节点 + 边**；`llm.py` 里保留了 LangChain 的可选适配函数，待后续单独实践。

## 2. 做了什么

| 项目 | 内容 |
|---|---|
| 版本 | langgraph 1.3.4（本机隔离环境实测） |
| 代码 | `src/app/graph.py`（`StateGraph` + `TypedDict` 状态） |
| 接口 | `GET /api/graph?question=...`，`main.py` 内**惰性导入**，未装 langgraph 时返回 503，不影响其它端点 |
| 测试 | `tests/test_graph.py` 3 个用例（节点序列、负例拒答、依赖意图），未装包自动跳过 |
| 依赖 | `requirements.txt` 中作为可选注释项 |

状态字段：`question`、`intent`、`task_ids`、`tool_results`、`answer`、`pending`、`trace`、`guard_hits`。

节点与边：

```
START → classify → tools → compose → safety_gate → audit → END
```

- `classify`：意图分类（依赖 / 完成校验 / 红线 / 总览），复用 `agent._intent` 的确定性路由，不调模型。
- `tools`：调用 `critical_path`、`blocked_tasks`、`safety_overrides`、`check_completion`，结果进 `tool_results`。
- `compose`：用 `agent._rule_answer` 生成结论与 `pending`，确定性、可离线复现。
- `safety_gate`：`guard.should_refuse` 负例拒答 + `answer_is_unsafe` 回答层越权措辞检查。
- `audit`：`audit.log` 写 JSONL，`type=langgraph`、`framework=LangGraph`，可按 `trace_id` 回放。

## 3. 运行记录（真实）

```bash
PYTHONPATH=src python -m app.graph "校验 T-004 的完成口径"
```

输出要点：

```
节点轨迹： classify → tools → compose → safety_gate → audit
意图： check ｜安全闸门命中： 0
【完成口径校验】
- T-004 消防设施验收（喷淋、灭火器、疏散指示）：不得完成；
  红线任务：缺失验收记录或验收时间未登记，不得标记完成；
  证据只有上传时间、无验收时间（验收照片只有上传日期）
【关键路径】T-001 → T-002 → T-003 → T-005 → T-006 → T-009
待人工确认： [{"task_id": "T-004", "reason": "需补证据/人工修复", "owner": "设施安全经理 傅景"}]
```

接口调用：`GET /api/graph?question=校验 T-004 的完成口径`，返回 `framework=LangGraph`、`nodes`、`trace` 与上述结论。**运行截图**：`docs/PR-Issue截图/提交截图-05-LangGraph运行.png`（内容取自该接口的真实响应）。

全量测试：`python -m unittest discover -s tests` → **14 个用例通过**（11 个规则用例 + 3 个 LangGraph 用例）。

## 4. 对照实验：图编排 vs 线性编排

|  | `agent.py`（纯 Python 线性） | `graph.py`（LangGraph） |
|---|---|---|
| 同样 5 个步骤 | 是 | 是 |
| 工具结果 | 相同（`tools.py` 纯函数） | 相同 |
| 负例拒答 | 在进入模型前拦截 | 在 `safety_gate` 节点拦截，`guard_hits=1` |
| 节点轨迹 | 手写 `trace` 列表 | 由 `StateGraph` 边驱动，`trace` 自动带 `node` 字段 |
| 模型调用 | 可选 Ollama 解释 | 不调模型，纯确定性（便于离线复现与对照） |
| 审计 | `type=agent` | `type=langgraph` + `framework=LangGraph` |

对照结论：引入 LangGraph 没有改变业务判定（同一套确定性工具），换来的是**编排显式化与轨迹可核验**；代价是多一个可选依赖，因此做了惰性导入与未安装时的 503 降级。

## 5. 小结与局限

一段话小结：LangGraph 适合本项目这种「步骤固定、需要安全闸门与审计回放」的智能体流程；用 `StateGraph` 把节点与边写出来后，意图路由、工具调用、拒答、留痕四件事各自可测，也更容易向老师展示「机制不是文档里写的词，而是代码里跑过的节点」。

**局限（不写成已完成）**：
- 本次只落地 **1/6**（LangGraph），其余 LangChain、LlamaIndex、CrewAI、Dify、LiteLLM 尚未逐一实践；`llm.py` 的 `langchain_chat` 只是可选适配函数，未装 `langchain-ollama`，不算命中。
- 图中没有条件分支/循环（当前为线性图）；未使用 checkpoint、持久化、人工中断（interrupt）等 LangGraph 进阶能力；人工确认仍由 `/api/confirmations` 端点承担。
- 图编排不调用模型，属确定性对照；Ollama 真实调用证据在 `/api/agent` 与 `docs/PR-Issue截图/提交截图-02-完成口径校验.png`。

## 6. 若继续补齐其余 5 个框架

按课程建议的最低标准「每个框架一段小结＋一次运行截图」，可依次：LangChain（装 `langchain-ollama`，跑通 `langchain_chat`）、LlamaIndex（用 `kb.json` 建索引做术语检索）、LiteLLM（统一 Ollama/云模型调用入口）、CrewAI（多角色：店长/安全经理/筹备专员）、Dify（工作流导出与对照）。每步一个 `docs/六框架实践-XXX.md` + 一张 `docs/PR-Issue截图/` 命名规范的截图 + 一个可运行脚本。
