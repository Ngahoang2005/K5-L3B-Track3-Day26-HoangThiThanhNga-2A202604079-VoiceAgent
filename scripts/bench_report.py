"""In bảng tóm tắt file JSON của voice_bench.py: python scripts/bench_report.py logs/t2.json"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from voice_agent.latency import summarize


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    for path in map(Path, sys.argv[1:]):
        data = json.loads(path.read_text(encoding="utf-8"))
        turns = [r for r in data["results"] if "question" in r]
        rows = [row for turn in turns for row in turn["rows"]]
        summary = {k: round(v, 2) for k, v in (summarize(rows) or {}).items()}
        split = sum(sum(r["role"] == "user" for r in t["rows"]) > 1 for t in turns)
        print(f"\n## {path.name} {data['overrides']} {data['results'][0]['log']}")
        print(f"{summary} | câu bị tách thành nhiều lượt: {split}/{len(turns)}")
        for turn in turns:
            print(f"- {turn['question']}")
            for row in turn["rows"]:
                print(f"    {row['role']}: {row.get('text', row.get('latency'))}")


if __name__ == "__main__":
    main()
