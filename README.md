# AI 日记（ai-diary）

本地优先的 AI 日记。对着麦克风说几句话，自动录音、离线转成文字、记到当天；忘记写的日子可以事后补录；月历上「哪天写了、哪天没写」一眼看清。

语音转写与 AI 摘要都在本地跑：桌面端 faster-whisper 离线转写，安卓端 sherpa-onnx（sense-voice）离线识别。默认不联网、不注册账号，日记内容不出本机。

## 功能

- **每日语音/文字日记**：录音 → 自动转文字 → 默认记到「今天」；不想说话也能直接打字
- **补录**：月历点任意历史日期，再录或再写即可补
- **月历视图**：有记录的日子绿色高亮，无记录灰显；当月记录天数/条数一目了然
- **回放与编辑**：每条语音可播放、可改文字与标签、可删除
- **草稿防丢**：文字输入停顿自动存草稿，切换日期不丢字
- **全文搜索**：SQLite FTS5 中文 bigram 索引
- **标签**：给记录打标签（如 `工作,生活`）
- **手动停止录音**：点录音按钮开始，再点一下停止并转写（不受环境噪音影响）
- **一键备份**：一致性复制数据库 + 录音目录
- **AI 摘要（可选，默认关闭）**：把一条记录总结成要点 + 待办，本地 Ollama 优先、OpenAI 兼容 BYOK 兜底
- **导出**：桌面端导出当月 Markdown；CLI 导出全部 JSON；安卓端 JSON 导入/导出
- **悬浮小框**：启动后是一个无边框胶囊小框，停在屏幕上方居中；灰色圆点按钮开始/停止录音，波形随音量跳动，点 `⤢` 展开完整界面，按住空白处可拖动，位置会记住
- **亮 / 暗主题**：一键切换，主题选择会记住

## 桌面端（Windows / macOS / Linux）

Python 3.11+ / PySide6 / faster-whisper / SQLite。

```bash
cd ai-diary
pip install -r requirements.txt
python -m src.main
```

Windows 下想无黑框启动（没有控制台窗口），双击根目录的 `start.vbs` 即可（等价于 `pythonw -m src.main`）。

首次转录自动下载 Whisper `small` 模型（约 460MB），完成后离线可用。默认走国内镜像 `hf-mirror.com`（`src/config.py` 的 `HF_ENDPOINT`，设 `None` 走官方直连），模型缓存到 `data/models/`。

> 若转录报 `metadata_errors`，说明 PyAV 过新：`pip install "av<19"`。

程序为**单实例**：重复启动不会新开窗口，只会把已打开的窗口带到前台。

### 界面

启动后先看到屏幕上方居中的悬浮小框：

- **圆点按钮**：点击开始录音，录音中变红，再点停止并转写
- **波形框**：录音时随麦克风音量实时跳动；转写时显示流动的等待波形；空闲时是一排小点
- **`⤢`**：展开完整界面（月历 + 当日记录 + 文字日记 + 设置）

小框无边框、置顶，按住空白处可拖动，位置会被记住。展开后右上角可切换深色主题、进入设置；紧凑状态和主题选择都保存在 `data/settings.json`。

### CLI

```bash
python -m src.cli date 2026-12-29          # 查看某天记录
python -m src.cli add 2026-12-29 --text "今天补一段" --tags 生活
python -m src.cli export-json --out data/exports/all.json
python -m src.cli stats                    # 当月统计
```

环境变量 `ANARLOG_DB_PATH` 可指定其他数据库文件。

### 配置

界面右上角「设置」可视化配置；也可改 `src/config.py`：

| 项 | 默认 | 说明 |
|---|---|---|
| `WHISPER_MODEL` | `small` | tiny / base / small / medium / large-v3 |
| `WHISPER_LANGUAGE` | `zh` | 转录语言；`None` = 自动检测 |
| `WHISPER_DEVICE` | `cpu` | `cpu` / `cuda`（需装 CUDA 运行时） |
| `RECORDING_RETENTION_DAYS` | `None` | 录音保留天数；`None` 永久，超期 wav 启动时自动清理 |
| `AI_SUMMARY_ENABLED` | `False` | 是否启用 AI 摘要 |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | `localhost:11434` / `qwen2.5:7b` | 本地 Ollama |
| `OPENAI_BASE_URL` / `OPENAI_API_KEY` / `OPENAI_MODEL` | 空 | OpenAI 兼容 BYOK |

界面设置持久化到 `data/settings.json`，缺失字段回退 `config.py` 默认值。

## 安卓端

Kotlin / Jetpack Compose / Room / AudioRecord / sherpa-onnx（sense-voice 离线中文识别）。数据独立于桌面端，通过 JSON 导入/导出互通。

```bash
bash build_android.sh        # 需 Android Studio / SDK / Gradle 就位
```

构建产物：`android/app/build/outputs/apk/debug/app-debug.apk`。

中文识别模型（sense-voice）需放到应用 `filesDir/models/sense-voice/`（`model.onnx` + `tokens.txt`），缺失时界面提示安装；录音功能仍可用，只是无法转文字。

**数据互通**：桌面端 `python -m src.cli export-json` 导出 → 安卓端导入即可。

## 数据与备份

全部数据就两个东西：

```
data/notepad.db        # SQLite（记录 + FTS 索引）
data/recordings/       # 录音 wav
```

整个 `data/` 复制即可备份；界面「备份」按钮做一致性 online backup（含 WAL）。`data/` 不入库（见 `.gitignore`）。

## 目录结构

```
ai-diary/
├── docs/PROJECT_PLAN.md   # 项目计划书
├── docs/COMPARISON.md     # 方案对比
├── src/                   # 桌面端
│   ├── main.py            # 入口（单实例）
│   ├── config.py          # 配置
│   ├── settings.py        # 运行时设置持久化
│   ├── db.py              # SQLite 数据层 + FTS5
│   ├── recorder.py        # 麦克风录音（手动停止）
│   ├── transcriber.py     # faster-whisper 离线转写
│   ├── ai_summary.py      # 可选 AI 摘要（Ollama / OpenAI 兼容）
│   ├── cli.py             # 命令行
│   └── ui/                # 月历 / 当日面板 / 悬浮小框 / 设置 / 主题
├── android/               # 安卓端
├── build_android.sh       # 安卓一键构建（Windows Git Bash）
├── requirements.txt
└── data/                  # 运行时数据（git 忽略）
```

## 设计思路

参考 [fastrepl/anarlog](https://github.com/fastrepl/anarlog) 的「本地优先 + 本地转录 + 本地 SQLite + BYOK」思路（详见 [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md)）：

- **本地捕获**：直接录本机麦克风，不依赖任何会议/云语音服务
- **本地转写**：Whisper / sherpa-onnx 全离线，语音不出本机
- **本地存储**：SQLite 存元数据，wav 存录音，一致性备份
- **可选 AI**：摘要默认关闭，显式配置后才联网（本地 Ollama 优先，BYOK 兜底）

## License

[MIT](LICENSE)
