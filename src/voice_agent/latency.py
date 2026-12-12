"""Đo latency tự động cho từng lượt (bài nâng cao C).

latency = từ lúc người dùng thật sự ngừng nói đến lúc bot bắt đầu phát tiếng.

VAD chỉ báo "đã ngừng nói" sau khi chờ đủ ``stop_secs`` im lặng, nên mốc bắt đầu phải lùi lại
``stop_secs``; nếu không, tăng VAD_STOP_SECS sẽ không hiện ra trong số đo. Ta cũng không dùng
``UserStoppedSpeakingFrame`` làm mốc vì frame đó phát ra sau STT và smart-turn.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from pathlib import Path

from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    MetricsFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.metrics.metrics import TTFBMetricsData
from pipecat.observers.base_observer import BaseObserver, FramePushed

from .transcript import read_transcript

SERVICES = ("stt", "llm", "tts")


class LatencyObserver(BaseObserver):
    """Gọi ``on_latency(latency, ttfb)`` một lần cho mỗi lượt người dùng → bot.

    ``ttfb`` là tổng TTFB theo từng service trong lượt; LLM thường chạy hai lần
    (chọn tool, rồi trả lời) nên giá trị ``llm`` gồm cả hai.
    """

    def __init__(
        self,
        on_latency: Callable[[float, dict[str, float]], None],
        now: Callable[[], float] = time.time,
    ):
        super().__init__()
        self._on_latency = on_latency
        self._now = now
        self._user_stopped_at: float | None = None
        self._ttfb: dict[str, float] = {}

    async def on_push_frame(self, data: FramePushed) -> None:
        # Một frame đi qua nhiều processor; chỉ tính lần đẩy đầu tiên.
        if not data.first_push:
            return
        frame = data.frame
        if isinstance(frame, VADUserStartedSpeakingFrame):
            self._user_stopped_at = None
            self._ttfb = {}
        elif isinstance(frame, VADUserStoppedSpeakingFrame):
            self._user_stopped_at = frame.timestamp - frame.stop_secs
        elif isinstance(frame, MetricsFrame):
            self._add_ttfb(frame)
        elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_at is not None:
            latency = self._now() - self._user_stopped_at
            self._user_stopped_at = None
            self._on_latency(latency, dict(self._ttfb))

    def _add_ttfb(self, frame: MetricsFrame) -> None:
        for item in frame.data:
            if not isinstance(item, TTFBMetricsData) or item.value <= 0:
                continue
            name = item.processor.lower()
            service = next((s for s in SERVICES if s in name), None)
            if service:
                self._ttfb[service] = self._ttfb.get(service, 0.0) + item.value


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank: luôn trả về một giá trị đã đo thật, không nội suy."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(pct / 100 * len(ordered)) - 1)]


def summarize(records: Iterable[dict]) -> dict[str, float] | None:
    """Tổng hợp các dòng ``role=latency``. None nếu chưa có lượt nào."""
    rows = [r for r in records if r.get("role") == "latency"]
    if not rows:
        return None
    values = [r["latency"] for r in rows]
    summary = {
        "turns": len(values),
        "mean": sum(values) / len(values),
        "p50": percentile(values, 50),
        "p90": percentile(values, 90),
    }
    for service in SERVICES:
        ttfb = [r["ttfb"][service] for r in rows if service in r.get("ttfb", {})]
        if ttfb:
            summary[f"{service}_ttfb"] = sum(ttfb) / len(ttfb)
    return summary


def load_records(paths: Iterable[Path]) -> list[dict]:
    return [record for path in paths for record in read_transcript(path)]
