# 语音记事本（Voice Notepad）

本地优先的每日语音记事本。对着麦克风说几句话，自动录音、转成文字并记到当天；忘记记的日子可以事后补录；主界面月历一眼看清「哪天有记录、哪天没记录」。数据全部在本机，默认不联网、不注册账号。

参考了 [fastrepl/anarlog](https://github.com/fastrepl/anarlog) 的「本地优先 + 本地转录 + 本地 SQLite + BYOK」思路。

## 功能

- **每日语音录入**：点击录音 → 说话 → 停止，自动转文字，默认记到「今天」
- **补录到过去某天**：月历点任意历史日期，再录音或写字即可补录
- **按月查看**：月历视图，有记录的日期绿色高亮，无记录的灰显；显示当月记录天数/条数
- **回放与编辑**：每条语音可播放、可改文字、可删除
- **文字笔记**：不想说话时可直接打字记录
- **全文搜索**：跨日期搜索，SQLite FTS5 中文索引（比 LIKE 快）
- **标签**：给记录打标签（如 工作,生活）
- **静音自动停止**：录音时静音约 2 秒自动结束
- **一键备份**：右上角「备份」，一致性复制数据库+录音
- **录音保留**：`RECORDING_RETENTION_DAYS` 可设保留天数，超期 wav 启动时清理
- **模型预热**：启动时后台加载 Whisper，首次录音不卡顿
- **设置对话框**：右上角「设置」，可视化配置模型/语言/保留/AI
- **草稿自动保存**：文字笔记输入停顿自动存草稿，切换日期恢复，防丢字
- **CLI**：`python -m src.cli date/add/export-json/stats`，可用 `ANARLOG_DB_PATH` 指定数据库
- **AI 摘要（可选，默认关闭）**：把一天转录总结成要点 + 待办，支持本地 Ollama 或自带 API Key
- **导出当月**：导出 Markdown；CLI 可导出全部 JSON
- **深色模式**：右上角切换

## 环境要求

- Windows / macOS / Linux
- Python 3.11+（已在 3.14 验证）
- 有麦克风

## 安装

```bash
cd voice-notepad
pip install -r requirements.txt
```

> 若转录报 `metadata_errors` 相关错误，说明 PyAV 版本过新，请固定：`pip install "av<19"`。

首次转录时会自动下载 Whisper 模型（默认 `small`，约 460MB），下载完成后离线可用。
下载走国内镜像 `hf-mirror.com`（在 `src/config.py` 的 `HF_ENDPOINT` 配置，`None` 则官方直连），缓存到 `data/models/`，避免直连 HuggingFace 大文件中断。

## 运行

```bash
python -m src.main
```

> 程序为**单实例**：重复启动（含双击桌面快捷方式多次）不会新开窗口，只会把已打开的窗口带到前台。
> 桌面已放置快捷方式 `语音记事本.bat`（无控制台窗口，`pythonw` 启动）。

## 目录结构

```
voice-notepad/
├── docs/PROJECT_PLAN.md      # 项目计划书
├── src/
│   ├── main.py               # 入口
│   ├── config.py             # 配置（路径/模型/主题/AI）
│   ├── db.py                 # SQLite 数据层
│   ├── recorder.py           # 麦克风录音
│   ├── transcriber.py        # faster-whisper 转录
│   ├── ai_summary.py         # 可选 AI 摘要
│   └── ui/                   # 月历 / 当日面板 / 主题
├── data/
│   ├── notepad.db            # SQLite（运行时生成）
│   └── recordings/           # 录音 wav
├── requirements.txt
└── README.md
```

## 配置（src/config.py）

| 项 | 默认 | 说明 |
|---|---|---|
| `WHISPER_MODEL` | `small` | tiny/base/small/medium/large-v3 |
| `WHISPER_LANGUAGE` | `zh` | 转录语言；`None`=自动 |
| `AI_SUMMARY_ENABLED` | `False` | 是否启用 AI 摘要 |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | 本地 Ollama |
| `OPENAI_BASE_URL/API_KEY/MODEL` | 空 | OpenAI 兼容 BYOK |

## 备份

数据就是 `data/notepad.db` + `data/recordings/*.wav`，整个 `data` 目录复制即可。

## 安卓端（android/）

手机端独立运行，功能与桌面端对齐：每日语音、补录、月历、标签、搜索。

- 技术：Kotlin + Jetpack Compose + Room(SQLite) + AudioRecord 录音 + sherpa-onnx 本地离线中文 ASR
- 数据独立于桌面端，通过 JSON 导出/导入互通（`EntryRepository.exportJson/importJson`）
- 构建：`bash build_android.sh`（需 Android Studio / SDK / Gradle 就位）
- 中文识别模型（sense-voice）放 `filesDir/models/sense-voice/`（model.onnx + tokens.txt），缺失时界面提示安装

> 数据互通：桌面端 `python -m src.cli export-json` 导出 JSON → 安卓端导入即可。
