from __future__ import annotations

import json

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    MetricsFrame,
    VADUserStartedSpeakingFrame,
    VADUserStoppedSpeakingFrame,
)
from pipecat.metrics.metrics import TTFBMetricsData
from pipecat.observers.base_observer import FramePushed
from pipecat.processors.frame_processor import FrameDirection

from voice_agent.cli import main
from voice_agent.latency import LatencyObserver, percentile, summarize
from voice_agent.transcript import TranscriptLogger, read_transcript


def pushed(frame, first_push=True):
    return FramePushed(None, None, frame, FrameDirection.DOWNSTREAM, 0, first_push)


def ttfb(processor, value):
    return MetricsFrame(data=[TTFBMetricsData(processor=processor, value=value)])


async def run(frames, now=102.0):
    seen = []
    observer = LatencyObserver(lambda lat, parts: seen.append((lat, parts)), now=lambda: now)
    for frame in frames:
        await observer.on_push_frame(pushed(frame))
    return seen


async def test_latency_includes_vad_silence():
    """VAD báo lúc t=100 sau 0.6s im lặng → người dùng ngừng nói lúc 99.4."""
    stop = VADUserStoppedSpeakingFrame(stop_secs=0.6, timestamp=100.0)
    seen = await run([stop, BotStartedSpeakingFrame()])
    assert seen[0][0] == pytest.approx(2.6)


async def test_greeting_is_not_measured_and_turn_counted_once():
    stop = VADUserStoppedSpeakingFrame(stop_secs=0.2, timestamp=100.0)
    bot = BotStartedSpeakingFrame
    assert len(await run([bot(), stop, bot(), bot()])) == 1


async def test_pause_inside_turn_uses_last_stop():
    seen = await run(
        [
            VADUserStoppedSpeakingFrame(stop_secs=0.0, timestamp=90.0),
            VADUserStartedSpeakingFrame(),
            VADUserStoppedSpeakingFrame(stop_secs=0.0, timestamp=101.0),
            BotStartedSpeakingFrame(),
        ]
    )
    assert [lat for lat, _ in seen] == [pytest.approx(1.0)]


async def test_ttfb_grouped_by_service_and_llm_calls_summed():
    seen = await run(
        [
            VADUserStoppedSpeakingFrame(stop_secs=0.0, timestamp=100.0),
            ttfb("OpenAISTTService#0", 0.5),
            ttfb("OpenAILLMService#0", 0.4),
            ttfb("OpenAILLMService#0", 0.3),
            ttfb("OpenAIRealtimeTTSService#0", 0.0),
            BotStartedSpeakingFrame(),
        ]
    )
    assert seen[0][1] == {"stt": pytest.approx(0.5), "llm": pytest.approx(0.7)}


async def test_repeated_push_of_same_frame_is_ignored():
    seen = []
    observer = LatencyObserver(lambda lat, parts: seen.append(parts), now=lambda: 101.0)
    metric = ttfb("OpenAILLMService#0", 0.4)
    stop = VADUserStoppedSpeakingFrame(stop_secs=0.0, timestamp=100.0)
    await observer.on_push_frame(pushed(stop))
    await observer.on_push_frame(pushed(metric))
    await observer.on_push_frame(pushed(metric, first_push=False))
    await observer.on_push_frame(pushed(BotStartedSpeakingFrame()))
    assert seen == [{"llm": 0.4}]


def test_percentile_and_summary():
    values = [float(v) for v in range(1, 11)]
    assert percentile(values, 90) == 9.0
    assert percentile([2.5], 90) == 2.5
    records = [{"role": "user", "text": "x"}]
    assert summarize(records) is None
    records += [{"role": "latency", "latency": v, "ttfb": {"llm": 0.5}} for v in (1.0, 3.0)]
    summary = summarize(records)
    assert summary["turns"] == 2
    assert summary["mean"] == 2.0
    assert summary["llm_ttfb"] == 0.5
    assert "stt_ttfb" not in summary


def test_transcript_and_cli(tmp_path, capsys):
    log = TranscriptLogger("abc", log_dir=tmp_path)
    log.write_latency(1.2341, {"llm": 0.5})
    assert read_transcript(log.path)[0]["latency"] == 1.234
    assert main(["latency", str(tmp_path / "transcript-*.jsonl")]) == 0
    assert "1.23" in capsys.readouterr().out

    empty = tmp_path / "empty.jsonl"
    empty.write_text(json.dumps({"role": "user", "text": "x"}), encoding="utf-8")
    assert main(["latency", str(empty)]) == 1
    assert main(["latency", str(tmp_path / "missing-*.jsonl")]) == 1
