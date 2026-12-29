# anarlog 深挖对比与优化建议

> 对比对象：fastrepl/anarlog 2.0（Rust + GPUI）vs 本项目（Python + PySide6）
> 调研日期：2026-12-23
> 结论：架构思路一致（本地优先 + 本地转录 + SQLite + BYOK），但 anarlog 有几处工程化细节值得借鉴，见 §4 优化清单。

---

## 1. anarlog 2.0 关键实现（深挖结果）

**架构（2026-12 重写为 2.0）**
- 原生 **Rust + GPUI**（从 Tauri/WebView 重写）。性能对比（macOS）：冷启动 5000 条笔记 4404ms→**248ms**；空闲内存 985MB→**52MB**。
- 单进程本地；音频本地捕获（**系统音频 + 麦克风**）→ **本地 VAD** → 转录引擎。

**数据流转（核心设计）**
```
音频采集 → 本地 VAD → 转录引擎(STT) → 本地 SQLite app.db + 独立录音文件
                                        └─→ 智能层(LLM)：摘要/标题/聊天（独立可配）
```
- **转录层与智能层彻底解耦**：STT（音频→文字）与 LLM（文字→摘要）可各自选 provider/model/base-url，互不影响。
- 存储：本地 `app.db`（笔记/转录/元数据/说话人/会话）+ 独立录音文件 + Markdown 导出。
- 录音**保留策略**可配：none / 1天 / 3天 / 1周 / 1月 / 永久。
- 全文搜索用 **Tantivy**（transport-neutral）。
- 编辑器：**TipTap JSON** + 后台自动保存 journal + 冲突保留草稿。
- **CLI + stdio MCP**：`anarlog --json`、`anarlog mcp`（只读、无端口），`--db-path`/`ANARLOG_DB_PATH`。
- 设置界面：Settings → Voice / Intelligence / Storage 分开配。
- 深色模式：source-derived light/dark **HSL tokens**（单一 token 源，不重复值）。

**转录平台差异（重要）**
- Apple Silicon：**实时**转录（Soniqo Parakeet 流式/批处理、Apple Speech）。
- Windows/Linux x64：**whisper.cpp 批处理**（非实时，录完再转），需 CPU 支持 AVX2/FMA/F16C/BMI2。
- Intel Mac：不支持内置离线转录。
- 兜底：自定义 Deepgram 兼容本地/局域网服务、NVIDIA Speech NIM、Amazon Bedrock。

**隐私/合规**
- 默认本地优先，云端可选；本地模式零子处理器接触内容。Fastrepl 不训练模型、不卖数据。
- 无 SOC2/ISO27001/HIPAA 声明。

---

## 2. 本项目当前实现

- **Python 3.14 + PySide6 + faster-whisper（批处理）+ SQLite**。
- 每日语音日记：录音→faster-whisper 转录→记到所选日期（默认今天），支持**补录到过去**、**月历视图着色**。
- 存储：`data/notepad.db`（entries 表）+ `data/recordings/*.wav`；Markdown 导出当月。
- 搜索：SQL `LIKE`。
- 标签、文字笔记、回放/编辑/删除、深色模式、AI 摘要（Ollama/BYOK，默认关）。
- 转录层与 AI 层在 `config.py` 已分离（WHISPER_MODEL / OLLAMA_MODEL / OPENAI_*）。

---

## 3. 架构对比

| 维度 | anarlog 2.0 | 本项目 | 差异评价 |
|---|---|---|---|
| 技术 | Rust + GPUI 原生 | Python + PySide6 | 性能 anarlog 强，但本项目场景轻量，PySide6 足够 |
| 启动/内存 | 冷启 248ms / 52MB | 冷启 ~几百 ms（懒加载模型） | 相当够用；本项目已懒加载 Whisper |
| 数据流 | 采集→VAD→STT→SQLite+音频 | 录音→STT→SQLite+音频 | **缺录音端 VAD**（见 O3） |
| STT/LLM 解耦 | 彻底解耦、可分别配置 | 已分离但需改配置文件 | **建议加设置界面**（O6） |
| 全文搜索 | Tantivy | SQL LIKE | **建议 SQLite FTS5**（O1） |
| 录音保留 | 可配 永久~不保存 | 永久保存 | **建议加保留+清理**（O2） |
| 备份/一致性 | 强调 WAL 一致性、备份 | 单文件+wav，无备份按钮 | **建议加一键备份**（O4） |
| 模型下载 | 显示进度 | 懒加载会卡 UI | **建议后台下载+进度**（O5） |
| 编辑器 | TipTap 富文本+自动保存 | QTextEdit | 语音日记够用；可加**草稿自动保存**（O7） |
| CLI/MCP | 有，供脚本/agent | 无 | **可选加 CLI**（O8） |
| 导出 | Markdown/JSON | Markdown | 可加 JSON（O8） |
| 深色模式 | HSL tokens | QSS | 已够用 |

---

## 4. 优化清单

### 高价值（建议实施）
| # | 优化 | 说明 |
|---|---|---|
| **O1** | **SQLite FTS5 全文搜索** | 替换 `LIKE '%x%'`。跨大量记录检索更快，中文可配 `simple`/`unicode61` 分词。低风险。 |
| **O2** | **录音保留策略 + 定期清理** | 加配置：保留 永久/1月/1周/3天/1天；启动时清理过期 wav。防 `recordings/` 无限膨胀。 |
| **O3** | **录音端静音自动停止** | 采集时检测音量，静音约 2 秒自动结束。省手动点停止，体验更好。 |
| **O4** | **一键备份** | 复制 `data/` 到带时间戳的备份目录（含 WAL 检查点）。 |
| **O5** | **模型加载/下载后台化 + 进度提示** | 首次下载 small（~460MB）不卡 UI；显示"加载模型中…"。 |

### 中价值（按需）
| # | 优化 | 说明 |
|---|---|---|
| **O6** | **设置对话框** | 模型/语言/AI/录音保留可视化配置，替代手改 config.py。 |
| **O7** | **文字笔记草稿自动保存** | 输入中断/意外关闭不丢字。 |
| **O8** | **JSON 导出 + CLI** | `python -m src.cli --date ... ` 查询/补录/导出，便于脚本化。 |

### 低价值（暂缓）
- **O9 实时转录**：Windows 上 faster-whisper 是批处理；实时需 whisper.cpp 流式，复杂，本项目录完即转已够用。
- **O10 富文本编辑器**：语音日记文字简单，QTextEdit 足够。
- **O11 MCP 供 agent 读取**：可选，未来有需求再做。

---

## 5. 结论

anarlog 的**本地优先 + 转录/智能解耦 + SQLite + BYOK** 思路本项目已吸收。值得补的工程化细节集中在：**FTS5 搜索、录音保留清理、静音自动停止、一键备份、模型加载不卡 UI**。这些都不改变架构，风险低、收益明确。
