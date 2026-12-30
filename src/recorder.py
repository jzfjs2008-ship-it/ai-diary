"""麦克风录音：采集音频并保存为 wav。"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf

from . import config


class Recorder:
    """在后台线程采集麦克风音频，stop() 时写入 wav 文件。"""

    def __init__(
        self,
        sample_rate: int = config.SAMPLE_RATE,
        channels: int = config.CHANNELS,
    ) -> None:
        self.sample_rate = sample_rate
        self.channels = channels
        self._frames: list[np.ndarray] = []
        self._stream: sd.InputStream | None = None
        self.recording = False
        # 最近一帧的 RMS 音量（0~1），供波形显示
        self.level = 0.0
        # 静音自动停止：音量低于阈值持续超过 silence_limit 秒则触发
        self.silence_limit = config.SILENCE_AUTO_STOP_SEC
        self.silence_threshold = 0.01
        self._last_sound = time.monotonic()

    def start(self) -> None:
        """开始录音。调用前应确保无其他录音进行中。"""
        self._frames = []
        self.recording = True
        self.level = 0.0
        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="float32",
            callback=self._callback,
        )
        self._stream.start()

    def _callback(self, indata, frames, time_info, status) -> None:  # noqa: ANN001
        if self.recording:
            self._frames.append(indata.copy())
            # 静音检测：音量低于阈值视为静音，更新最近发声时间
            if indata.size:
                rms = float(np.sqrt(np.mean(indata**2)))
                self.level = rms
                if rms >= self.silence_threshold:
                    self._last_sound = time.monotonic()

    def auto_stop(self) -> bool:
        """是否应因持续静音而自动停止录音。"""
        if not self.recording:
            return False
        return (time.monotonic() - self._last_sound) > self.silence_limit

    def stop(self, out_path: Path) -> tuple[str, float] | None:
        """停止录音并写入 out_path。

        Returns:
            (wav 绝对路径字符串, 时长秒)；无有效音频时返回 None。
        """
        self.recording = False
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if not self._frames:
            return None
        audio = np.concatenate(self._frames, axis=0)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(out_path), audio, self.sample_rate)
        duration = len(audio) / self.sample_rate
        return str(out_path.resolve()), duration

    def cancel(self) -> None:
        """放弃本次录音，不落盘。"""
        self.recording = False
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self._frames = []


def list_input_devices() -> list[str]:
    """列出可用输入设备，便于排查麦克风问题。"""
    return [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0]
