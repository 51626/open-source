# f25015340 田志涛 · Ollama 本地部署

按课堂板书要求整理。文档名 = 学号（f25015340）+ 姓名（田志涛）+ ollama本地部署。
环境：Windows + Ollama 0.40.19，本地模型 `qwen3.5:4b`。

## 板书五步与对应截图

| # | 板书要求 | 对应截图 | 说明 |
|---|---|---|---|
| 1 | 安装 | 01 | Windows 版 Ollama 已安装可执行 |
| 2 | `ollama --version`（截图①） | 01 | 输出 `ollama version is 0.40.19` |
| 3 | `ollama run 模型名`（截图②） | 01 | 先下载再运行：`pulling manifest` → 2.3 GB 校验通过 → `success` |
| 4 | 运行 | 01 | 拉取完成后进入对话 |
| 5 | Cherry Studio 聊天 UI（截图③） | **04** | 顶部标识 `qwen3.5:4b \| Ollama`，回答方为本地 Ollama 模型 |
| 附 | 本地模型确认 | 05 | `ollama list`：`qwen3.5:4b` 3.3 GB 已在本地 |

## 截图清单

| 文件 | 内容 |
|---|---|
| `01-Ollama安装与拉取模型-qwen3.5-4b.png` | 命令行：`ollama --version`（0.40.19）+ `ollama run` 拉取 2.3 GB 模型并校验成功 |
| `02-Ollama本地对话-模型身份确认.png` | Ollama 自带界面提问「你是什么模型」（补充证据） |
| `03-Ollama本地对话-开店筹备建议.png` | Ollama 自带界面就课程项目提问（补充证据） |
| `04-CherryStudio-连接Ollama-qwen3.5-4b.png` | **Cherry Studio 连接本地 Ollama**：顶部 `qwen3.5:4b \| Ollama`，深度思考 5.7 秒后回答「我是通义千问（Qwen）系列最新迭代版本 Qwen3.5」 |
| `05-Ollama模型列表.png` | 命令行 `ollama list`：本地已存在 `qwen3.5:4b`（ID `d8b0f5e9760c`，3.3 GB） |

## 验收要点

- 第 5 步要求的是 **Cherry Studio / Open WebUI 这类第三方聊天客户端**，用于验证本地模型可通过标准接口被外部 UI 调用；Ollama 自带的 Chat 界面不计入该步，故 02、03 仅作补充。
- 截图 04 中模型标识为 `qwen3.5:4b | Ollama`，回答内容未出现任何云端平台字样，可证明推理在本地完成。
- 本地 `ollama list` 记录（见截图 05）：`qwen:latest`（2.3 GB）、`qwen3.5:4b`（3.3 GB）、`qwen3.5:0.8b`（833 MB）。

## 备注

- 截图 01 的拉取体积为 2.3 GB，与 `qwen:latest` 一致；板书指定的 `qwen3.5:4b`（3.3 GB）由截图 05 的 `ollama list` 佐证已在本地，并在截图 04 中被 Cherry Studio 实际调用。
- 早期误归档的一张 GLM-4.5-Flash 截图（与本题无关）已移除。
