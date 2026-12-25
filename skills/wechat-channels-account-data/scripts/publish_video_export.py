#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def number(value: str):
    text = str(value or "").replace(",", "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return text

def parse_csv(source: Path) -> list[dict]:
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    header_index = next(
        (index for index, row in enumerate(rows) if "时间" in row and "播放" in row),
        None,
    )
    if header_index is None:
        raise ValueError("视频号官方报表缺少时间和播放字段")
    headers = rows[header_index]
    records = []
    for row in rows[header_index + 1 :]:
        if not any(str(value).strip() for value in row):
            continue
        record = {}
        for index, header in enumerate(headers):
            value = row[index] if index < len(row) else ""
            record[header] = value.strip() if header == "时间" else number(value)
        records.append(record)
    if not records:
        raise ValueError("视频号官方报表没有可发布的数据行")
    return records

def atomic_json(target: Path, payload: dict) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix=".current.", suffix=".json", dir=target.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--vault-root", type=Path, required=True)
    parser.add_argument("--captured-at", default=None)
    args = parser.parse_args()
    source = args.input.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    daily = parse_csv(source)
    metric_keys = [key for key in daily[0] if key != "时间"]
    summary = {
        key: sum(value for item in daily if isinstance((value := item.get(key)), (int, float)))
        for key in metric_keys
    }
    captured_at = args.captured_at or iso_now()
    target = args.vault_root.expanduser().resolve() / "30_self_media" / "channels" / "current.json"
    payload = {
        "schemaVersion": 1,
        "platform": "channels",
        "capturedAt": captured_at,
        "demoMode": False,
        "sourceKind": "official-visible-export",
        "dataQuality": {"status": "passed", "rowCount": len(daily)},
        "coverage": {
            "status": "video-data",
            "followers": "not_collected",
            "imageText": "not_collected",
            "live": "not_collected",
            "commerce": "not_collected",
        },
        "channels": {
            "available": True,
            "sourceFile": source.name,
            "summary": summary,
            "daily": daily,
        },
    }
    atomic_json(target, payload)
    print(json.dumps({"status": "complete", "current": str(target), "rows": len(daily)}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
