# 语音记事本（Voice Notepad）

本地优先的每日语音记事本。对着麦克风说几句话，自动录音、转成文字并记到当天；忘记记的日子可以事后补录；月历上「哪天有记录、哪天没记录」一眼看清。

数据全部在本机，默认不联网、不注册账号。桌面端用本地 Whisper 离线转写，安卓端用 sherpa-onnx 本地离线识别，隐私可控。

## 功能

- **每日语音录入**：录音 → 说话 → 停止，自动转文字，默认记到「今天」
- **补录到过去某天**：月历点任意历史日期，再录音或写字即可补录
- **月历视图**：有记录的日期绿色高亮，无记录灰显；显示当月记录天数/条数
- **回放与编辑**：每条语音可播放、可改文字与标签、可删除
- **文字笔记**：不想说话时可直接打字，输入停顿自动存草稿，切换日期不丢字
- **全文搜索**：SQLite FTS5 中文 bigram 索引
- **标签**：给记录打标签（如 `工作,生活`）
- **静音自动停止**：录音时静音约 2 秒自动结束
- **一键备份**：一致性复制数据库 + 录音目录
- **AI 摘要（可选，默认关闭）**：把一条记录总结成要点 + 待办，支持本地 Ollama 或 OpenAI 兼容 BYOK
- **导出**：桌面端导出当月 Markdown；CLI 可导出全部 JSON；安卓端可导出/导入 JSON
- **深色模式**：右上角切换

## 桌面端（Windows / macOS / Linux）

技术栈：Python 3.11+ / PySide6 / faster-whisper / SQLite。

```bash
cd voice-notepad
pip install -r requirements.txt
python -m src.main
```

首次转录会自动下载 Whisper `small` 模型（约 460MB），下载完成后离线可用。默认走国内镜像 `hf-mirror.com`（`src/config.py` 的 `HF_ENDPOINT`，设为 `None` 则官方直连），模型缓存到 `data/models/`。

> 若转录报 `metadata_errors`，说明 PyAV 过新：`pip install "av<19"`。

程序为**单实例**：重复启动不会新开窗口，只会把已打开的窗口带到前台。

### CLI

```bash
python -m src.cli date 2026-12-23          # 查看某天记录
python -m src.cli add 2026-12-23 --text "今天补一条" --tags 工作
python -m src.cli export-json --out data/exports/all.json
python -m src.cli stats                     # 当月统计
```

可用环境变量 `ANARLOG_DB_PATH` 指定其他数据库文件。

### 配置

界面右上角「设置」可可视化配置；也可直接改 `src/config.py`：

| 项 | 默认 | 说明 |
|---|---|---|
| `WHISPER_MODEL` | `small` | tiny / base / small / medium / large-v3 |
| `WHISPER_LANGUAGE` | `zh` | 转录语言；`None` = 自动检测 |
| `WHISPER_DEVICE` | `cpu` | `cpu` / `cuda`（需装 CUDA 运行时） |
| `RECORDING_RETENTION_DAYS` | `None` | 录音保留天数；`None` 永久保留，超期 wav 启动时自动清理 |
| `AI_SUMMARY_ENABLED` | `False` | 是否启用 AI 摘要 |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | `localhost:11434` / `qwen2.5:7b` | 本地 Ollama |
| `OPENAI_BASE_URL` / `OPENAI_API_KEY` / `OPENAI_MODEL` | 空 | OpenAI 兼容 BYOK |

界面设置持久化到 `data/settings.json`，缺失字段回退 `config.py` 默认值。

## 安卓端

技术栈：Kotlin / Jetpack Compose / Room / AudioRecord 录音 / sherpa-onnx 本地离线中文识别（sense-voice）。数据独立于桌面端，通过 JSON 导出/导入互通。

```bash
bash build_android.sh        # 需 Android Studio / SDK / Gradle 就位
```

构建产物在 `android/app/build/outputs/apk/debug/app-debug.apk`。

中文识别模型（sense-voice）需放到应用 `filesDir/models/sense-voice/`（`model.onnx` + `tokens.txt`），缺失时界面提示安装，录音功能仍可用但无法转文字。

**数据互通**：桌面端 `python -m src.cli export-json` 导出 → 安卓端导入即可。

## 数据与备份

全部数据就两个东西：

```
data/notepad.db        # SQLite（记录 + FTS 索引）
data/recordings/       # 录音 wav
```

整个 `data/` 目录复制即可备份；界面「备份」按钮做一致性 online backup（含 WAL）。`data/` 不纳入版本库（见 `.gitignore`）。

## 目录结构

```
voice-notepad/
├── docs/PROJECT_PLAN.md   # 项目计划书
├── docs/COMPARISON.md     # 方案对比
├── src/                   # 桌面端
│   ├── main.py            # 入口（单实例）
│   ├── config.py          # 配置
│   ├── settings.py        # 运行时设置持久化
│   ├── db.py              # SQLite 数据层 + FTS5
│   ├── recorder.py        # 麦克风录音（静音自动停止）
│   ├── transcriber.py     # faster-whisper 本地转录
│   ├── ai_summary.py      # 可选 AI 摘要（Ollama / OpenAI 兼容）
│   ├── cli.py             # 命令行
│   └── ui/                # 月历 / 当日面板 / 设置 / 主题
├── android/               # 安卓端（Kotlin + Compose + Room + sherpa-onnx）
├── build_android.sh       # 安卓一键构建（Windows Git Bash）
├── requirements.txt
└── data/                  # 运行时数据（git 忽略）
    ├── notepad.db
    ├── recordings/
    └── models/            # Whisper 模型缓存
```

## 设计思路

参考 [fastrepl/anarlog](https://github.com/fastrepl/anarlog) 的「本地优先 + 本地转录 + 本地 SQLite + BYOK」思路（详见 [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md)）：

- **本地捕获**：直接录本机麦克风，不依赖任何会议/云语音服务
- **本地转录**：Whisper / sherpa-onnx 全离线，语音不出本机
- **本地存储**：SQLite 存元数据，wav 存录音，一致性备份
- **可选 AI**：摘要默认关闭，显式配置后才联网（本地 Ollama 优先，BYOK 兜底）

## License

个人项目，未指定开源协议（保留所有权利）。
