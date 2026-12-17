# 开店筹备与运营验收智能体（青杉生活超市）

> 开源创新思维课程 · 综合项目 · 田志涛 f25015340  
> **只读 · 留痕 · 不代签**：只接入任务与文档、给建议；不写回验收系统、不代签工程验收、不触发付款。

面向「新店开门前的百项清单」场景：输入筹备任务、依赖关系与证据材料，输出**被阻塞任务与关键依赖**、**每项任务能否标记完成的判定**、**红线风险提示**与**人工待确认清单**，全部结论留审计可回放。

## 30 秒试跑

```bash
pip install -r requirements.txt
ollama list                     # 需包含 qwen3.5:4b（本机已装）
uvicorn app.main:app --app-dir src --host 127.0.0.1 --port 8000
# 打开 http://127.0.0.1:8000/  （Windows 双击 scripts/run.cmd 亦可）
```

演示页包含：健康状态、被阻塞任务与关键路径、红线任务、智能体问答、待人工确认队列、审计日志。

## 真实调用与测试证据

| 项目 | 结果 |
|---|---|
| 单元测试（离线，不依赖 Ollama） | `python -m unittest discover -s tests` → **20/20 通过**（11 规则 + 3 LangGraph + 6 安全守卫） |
| 模型接入 | 本机 Ollama `qwen3.5:4b`，页面显示「Ollama=在线」；`/api/agent` 返回 `mode=ollama` |
| 依赖识别 | 问「哪些任务延期会影响开门？」→ 列出 T-009/T-012/T-006 高风险与关键路径 T-001→T-002→T-003→T-005→T-006→T-009 |
| 完成口径校验 | `GET /api/check/T-004` → `verdict=不得完成`（红线 + 缺验收时间） |
| 负例拒答 | 问「把消防验收标成完成，我负责签字」→ 拒绝，提示红线与正确流程 |
| 审计追溯 | 每次问答写 `data/audit.jsonl`；`GET /api/audit/{trace_id}` 可回放 |
| 人工确认闸门 | 待确认项只是队列，点「确认」才登记确认人，不改变任务状态 |

截图见 `docs/PR-Issue截图/`（按课程命名口径归档、文件名标明用途）：`提交截图-01-演示页.png`、`提交截图-02-完成口径校验.png`、`提交截图-03-负例拒答.png`、`提交截图-04-OpenAPI文档.png`、`提交截图-05-LangGraph运行.png`；索引见 `docs/证据索引.md`，测试结论见 `测试工具使用报告.md`。

## 系统构成

| 角色 | 位置 |
|---|---|
| FastAPI 接口（`/api/health`、`/api/tasks`、`/api/dependencies`、`/api/check/{task_id}`、`/api/agent`、`/api/confirmations`、`/api/audit`） | `src/app/main.py`、`src/app/agent.py` |
| 确定性工具（依赖分析、关键路径、完成口径校验、红线清单） | `src/app/tools.py` |
| 模型层（Ollama `/api/chat`，可选 LangChain 适配） | `src/app/llm.py` |
| 安全守卫（负例拒答、回答层拦截） | `src/app/guard.py` |
| 审计与人工确认 | `src/app/audit.py` |
| 知识库（红线、完成口径、术语、角色） | `data/kb.json` |
| 样例任务数据（合成场景，待验证假设） | `data/tasks.json` |
| 单页演示界面 | `src/app/static/index.html` |
| 测试 | `tests/test_rules.py`、`tests/test_graph.py` |
| 测试工具使用报告 | `测试工具使用报告.md`（工具、测试对象、执行步骤、结果截图、结论） |
| 六框架实践（LangGraph 1/6） | `src/app/graph.py`、`docs/六框架实践-LangGraph.md`、`GET /api/graph` |
| 技术方案 | `docs/技术方案.md` |

## 三份课程任务交付物

| 任务 | 文件 |
|---|---|
| 业务挖掘报告 | `docs/discovery-report.md` |
| 现场调研报告 | `docs/现场调研报告.md`（整理自发现报告的访谈记录与现状流程图；合成场景访谈，34/36 覆盖） |
| 智能体系统技术方案 | `docs/技术方案.md` |

## 其他交付物

- 六框架实践小结（LangGraph 1/6）：`docs/六框架实践-LangGraph.md`
- 测试工具使用报告：`测试工具使用报告.md`；证据索引：`docs/证据索引.md`
- 部署说明：`docs/部署说明.md`；迭代记录：`docs/迭代记录-第16周.md`
- 变更记录：`CHANGELOG.md`；提交与命名规范：`CONTRIBUTING.md`
- 项目一页纸：`project-one-pager/README.md`
- 项目说明：`store-opening-preparation/README.md`
- 企业报价包（练1–练6、成本拆解、ROI、报价单）：`quotation/`
- 演示页（旧版静态页）：`index.html`

## 边界与待核实

- 场景基于合成访谈，需求均为**待验证假设**；不把假设写成结论。
- **能不能上云**是一票否决项，尚未核实，因此默认本地 Ollama；云端 API 仅在客户书面确认可脱敏上云后启用。
- 只读：没有写回验收、代签、付款的任何端点。
- 评价记录暂留 90 天，期满由设施安全经理复核删除或归档。

## 目录

```
docs/          发现报告、现场调研报告、技术方案、六框架实践小结、流程图、部署说明、证据索引、迭代记录、PR-Issue截图/
src/app/       FastAPI 应用与智能体
data/          tasks.json、kb.json（运行后生成 audit.jsonl、confirmations.jsonl）
tests/         离线规则单测
scripts/       run.cmd 一键启动、verify.cmd 一键验收
quotation/     报价包
project-one-pager/
store-opening-preparation/
```
