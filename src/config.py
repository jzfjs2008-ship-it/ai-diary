"""全局配置：路径、转录模型、主题等。"""
from __future__ import annotations

from pathlib import Path

# 项目根目录（src 的上一级）
ROOT_DIR = Path(__file__).resolve().parent.parent

# 数据目录
DATA_DIR = ROOT_DIR / "data"
RECORDINGS_DIR = DATA_DIR / "recordings"
DB_PATH = DATA_DIR / "notepad.db"
BACKUP_DIR = DATA_DIR / "backups"
# 模型缓存目录（本地，便于管理与备份）
MODEL_DIR = DATA_DIR / "models"
# HuggingFace 镜像端点：国内下载大模型用 hf-mirror 更稳；None = 官方直连
HF_ENDPOINT: str | None = "https://hf-mirror.com"

# 转录模型配置
# 可用模型：tiny / base / small / medium / large-v3
# small：约 460MB，中文质量与速度均衡（默认）
# large-v3：更准但更慢、更大
WHISPER_MODEL = "small"
# 转录语言：zh = 中文；None = 自动检测
WHISPER_LANGUAGE = "zh"
# 设备：cpu / auto / cuda
# 注意：Windows 上 "auto" 可能误选 CUDA，但本机无 CUDA 运行时(cublas64_12.dll)，
# 会报 "Library cublas64_12.dll is not found"。默认 cpu 最稳；要用 GPU 需装 CUDA 运行时再设 cuda。
WHISPER_DEVICE = "cpu"
# 计算类型：int8（CPU 快）/ float16（GPU）
WHISPER_COMPUTE_TYPE = "int8"

# 录音参数
SAMPLE_RATE = 16000
CHANNELS = 1
# 录音保留策略：None=永久保留；如 7/30 = 保留最近 N 天，超期 wav 启动时清理
RECORDING_RETENTION_DAYS: int | None = None
# 静音自动停止：静音持续超过该秒数自动结束录音
SILENCE_AUTO_STOP_SEC = 2.0

# AI 摘要（可选，默认关闭）
AI_SUMMARY_ENABLED = False
# 本地 Ollama 默认地址（可选）
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen2.5:7b"
# 或 OpenAI 兼容接口（BYOK）
OPENAI_BASE_URL = ""
OPENAI_API_KEY = ""
OPENAI_MODEL = ""


def ensure_dirs() -> None:
    """确保数据目录存在。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
