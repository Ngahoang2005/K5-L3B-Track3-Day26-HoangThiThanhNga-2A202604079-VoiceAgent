"""Hỏi agent bằng âm thanh qua WebRTC, như một trình duyệt, để đo lặp lại được.

Câu hỏi là giọng TỔNG HỢP (OpenAI TTS), không phải người thật: đo latency và so sánh cấu hình thì
công bằng, nhưng dễ nghe hơn giọng người trong môi trường ồn. Agent chạy nguyên pipeline thật
và tự ghi transcript + latency vào logs/.

    python scripts/voice_bench.py --out logs/bench-eval.json
    python scripts/voice_bench.py --set tuning --out logs/bench-vad06.json VAD_STOP_SECS=0.6

Biến dạng TÊN=giá_trị ghi đè .env cho riêng lần chạy đó.
"""

from __future__ import annotations

import argparse
import asyncio
import fractions
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import av
import httpx
import numpy as np
from aiortc import MediaStreamTrack, RTCPeerConnection, RTCSessionDescription
from openai import OpenAI

from voice_agent.config import PROJECT_ROOT, load_config
from voice_agent.transcript import LOG_DIR, read_transcript

RATE = 48000
FRAME = RATE // 50
# "|" là một quãng ngập ngừng 0.8 giây giữa câu, dùng để lộ lỗi cắt lời.
PAUSE_SECS = 0.8
TUNING = [
    "Văn Miếu mở cửa mấy giờ?",
    "Em là sinh viên thì vé bao nhiêu tiền?",
    "Vé vào lăng Bác bao nhiêu tiền?",
    "Cho mình hỏi là, | đi xe buýt số mấy thì tới được Văn Miếu?",
    "Mình muốn biết, | tour buổi tối có vào hôm nào?",
    "Ở đây có tất cả mấy tấm bia tiến sĩ?",
]


def synthesize(client: OpenAI, text: str) -> np.ndarray:
    """PCM 48 kHz mono; cache trong logs/ để mọi cấu hình nghe đúng cùng một âm thanh."""
    cache = LOG_DIR / "bench-audio" / f"{hashlib.sha1(text.encode()).hexdigest()[:12]}.npy"
    if cache.exists():
        return np.load(cache)
    audio = client.audio.speech.create(
        model="gpt-4o-mini-tts",
        voice="alloy",
        input=text,
        instructions="Người Việt hỏi đường, nói tự nhiên bằng tiếng Việt.",
        response_format="pcm",
    ).read()
    pcm = np.repeat(np.frombuffer(audio, dtype=np.int16), 2)
    loud = np.flatnonzero(np.abs(pcm.astype(np.int32)) > 300)
    pcm = pcm[loud[0] : loud[-1] + 1]  # bỏ im lặng hai đầu để quãng nghỉ đúng như thiết kế
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, pcm)
    return pcm


def question_audio(client: OpenAI, question: str) -> np.ndarray:
    parts: list[np.ndarray] = []
    for piece in question.split("|"):
        if parts:
            parts.append(np.zeros(int(PAUSE_SECS * RATE), dtype=np.int16))
        parts.append(synthesize(client, piece.strip()))
    return np.concatenate(parts)


class Microphone(MediaStreamTrack):
    kind = "audio"

    def __init__(self) -> None:
        super().__init__()
        self._pcm = np.zeros(0, dtype=np.int16)
        self._pts = 0
        self._start: float | None = None

    def say(self, pcm: np.ndarray) -> None:
        self._pcm = np.concatenate([self._pcm, pcm])

    @property
    def speaking(self) -> bool:
        return len(self._pcm) > 0

    async def recv(self) -> av.AudioFrame:
        if self._start is None:
            self._start = time.monotonic()
        await asyncio.sleep(max(0.0, self._start + self._pts / RATE - time.monotonic()))
        chunk, self._pcm = self._pcm[:FRAME], self._pcm[FRAME:]
        chunk = np.pad(chunk, (0, FRAME - len(chunk)))
        frame = av.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate, frame.pts = RATE, self._pts
        frame.time_base = fractions.Fraction(1, RATE)
        self._pts += FRAME
        return frame


class Speaker:
    """Theo dõi lần cuối nghe thấy tiếng bot."""

    def __init__(self) -> None:
        self.last_heard = 0.0

    async def listen(self, track: MediaStreamTrack) -> None:
        while True:
            frame = await track.recv()
            if np.abs(frame.to_ndarray().astype(np.int32)).max() > 200:
                self.last_heard = time.monotonic()

    async def wait_quiet(self, secs: float = 1.5, timeout: float = 40) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and time.monotonic() - self.last_heard < secs:
            await asyncio.sleep(0.05)


async def ask(mic, speaker, log: Path, question: str, pcm, interrupt_with=None) -> dict:
    before = len(read_transcript(log))
    asked = time.monotonic()
    mic.say(pcm)
    while mic.speaking:
        await asyncio.sleep(0.02)
    if interrupt_with is not None:
        while speaker.last_heard < asked:
            await asyncio.sleep(0.02)
        await asyncio.sleep(1.5)
        mic.say(interrupt_with)
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        await asyncio.sleep(0.1)
        rows = read_transcript(log)[before:]
        if rows and rows[-1]["role"] == "assistant" and not rows[-1].get("interrupted"):
            await speaker.wait_quiet()
            if len(read_transcript(log)) == before + len(rows):
                break
    return {"question": question, "rows": read_transcript(log)[before:]}


async def session(port: int, questions: list[str], client: OpenAI, interrupt: bool) -> list[dict]:
    audio = [question_audio(client, q) for q in questions]
    known = set(LOG_DIR.glob("transcript-*.jsonl"))
    pc, mic, speaker = RTCPeerConnection(), Microphone(), Speaker()
    channel = pc.createDataChannel("chat", ordered=True)
    pc.addTransceiver(mic, direction="sendrecv")
    tasks = []

    @pc.on("track")
    def on_track(track):
        tasks.append(asyncio.create_task(speaker.listen(track)))

    @channel.on("open")
    def on_open():
        data = {"version": "1.0.0", "about": {"library": "voice-bench"}}
        channel.send(
            json.dumps({"label": "rtvi-ai", "type": "client-ready", "id": "1", "data": data})
        )

    await pc.setLocalDescription(await pc.createOffer())
    async with httpx.AsyncClient(timeout=60) as http:
        offer = {"sdp": pc.localDescription.sdp, "type": pc.localDescription.type}
        answer = (await http.post(f"http://localhost:{port}/api/offer", json=offer)).json()
    await pc.setRemoteDescription(RTCSessionDescription(answer["sdp"], answer["type"]))

    try:
        async with asyncio.timeout(60):
            while not (new := set(LOG_DIR.glob("transcript-*.jsonl")) - known):
                await asyncio.sleep(0.1)
            while not speaker.last_heard:
                await asyncio.sleep(0.1)
        log = new.pop()
        await speaker.wait_quiet()
        results = []
        if interrupt:
            # Câu đầu bị câu thứ hai chen ngang khi bot đang trả lời.
            results.append(await ask(mic, speaker, log, questions[0], audio[0], audio[1]))
        else:
            for question, pcm in zip(questions, audio, strict=True):
                results.append(await ask(mic, speaker, log, question, pcm))
                print(json.dumps(results[-1], ensure_ascii=False), flush=True)
        return [{"log": log.name}, *results]
    finally:
        for task in tasks:
            task.cancel()
        await pc.close()


def wait_for_server(port: int, server: subprocess.Popen) -> None:
    for _ in range(120):
        if server.poll() is not None:
            raise RuntimeError("Agent dừng ngay khi khởi động; xem file .log")
        try:
            httpx.get(f"http://localhost:{port}/status", timeout=2)
            return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise RuntimeError("Agent không khởi động được")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--set", choices=("eval", "tuning", "interrupt"), default="eval")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--port", type=int, default=7871)
    parser.add_argument("overrides", nargs="*", help="TÊN=giá_trị")
    args = parser.parse_args()

    if args.set == "eval":
        cases = json.loads((PROJECT_ROOT / "eval/questions.json").read_text(encoding="utf-8"))
        # Câu không dấu chỉ để thử retrieval; TTS cần bản có dấu ("spoken") mới đọc đúng.
        questions = [c.get("spoken", c["question"]) for c in cases]
    elif args.set == "tuning":
        questions = TUNING
    else:
        questions = ["Tour đêm có gì hay?", "Văn Miếu mở cửa mấy giờ?"]

    client = OpenAI(api_key=load_config().api_key("openai"))
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        **dict(o.split("=", 1) for o in args.overrides),
    }
    with args.out.with_suffix(".log").open("wb") as log:
        server = subprocess.Popen(
            [sys.executable, "-m", "voice_agent.bot", "--port", str(args.port)],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            wait_for_server(args.port, server)
            results = asyncio.run(
                session(args.port, questions, client, interrupt=args.set == "interrupt")
            )
        finally:
            server.terminate()
            server.wait()
    data = {"overrides": args.overrides, "results": results}
    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
