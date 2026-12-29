"""语音转写：本地 faster-whisper，离线、支持中文。"""
from __future__ import annotations

import os
import threading

from . import config


def _setup_hf() -> None:
    """把模型下载指向国内镜像（在导入 faster_whisper 前调用）。"""
    if config.HF_ENDPOINT:
        os.environ.setdefault("HF_ENDPOINT", config.HF_ENDPOINT)


class Transcriber:
    """懒加载 Whisper 模型并转写音频为文字。"""

    def __init__(
        self,
        model_size: str = config.WHISPER_MODEL,
        device: str = config.WHISPER_DEVICE,
        compute_type: str = config.WHISPER_COMPUTE_TYPE,
        language: str | None = config.WHISPER_LANGUAGE,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.language = language
        self._model = None
        self._load_error: str | None = None
        self._lock = threading.Lock()

    def _load(self) -> None:
        if self._model is not None or self._load_error:
            return
        with self._lock:
            if self._model is not None or self._load_error:
                return
            try:
                _setup_hf()  # 镜像在 import 前生效
                from faster_whisper import WhisperModel
            except ImportError as e:  # pragma: no cover
                self._load_error = f"未安装 faster-whisper：{e}"
                raise RuntimeError(self._load_error) from e

            kwargs = {"download_root": str(config.MODEL_DIR)}
            try:
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                    **kwargs,
                )
            except Exception:  # 设备/计算类型不匹配时回退 CPU int8
                # 设备/计算类型不匹配时回退 CPU int8
                try:
                    self._model = WhisperModel(
                        self.model_size, device="cpu", compute_type="int8", **kwargs
                    )
                except Exception as e2:  # noqa: BLE001
                    self._load_error = f"模型加载失败：{e2}"
                    raise RuntimeError(self._load_error) from e2

    def preload(self) -> None:
        """后台预热：首次会下载/加载模型，避免首次录音转写卡顿。"""
        try:
            self._load()
        except RuntimeError:
            pass

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def transcribe(self, audio_path: str) -> str:
        """转写音频为纯文本。"""
        self._load()
        assert self._model is not None, self._load_error or "模型未加载"
        segments, _info = self._model.transcribe(
            audio_path,
            language=self.language,
            vad_filter=True,
        )
        text = "".join(seg.text for seg in segments).strip()
        return text
