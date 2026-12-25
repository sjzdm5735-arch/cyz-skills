#!/usr/bin/env python3
"""Validate and atomically publish verified WeChat Channels modules."""
from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
from pathlib import Path

REQUIRED_COLUMNS = {
    "followers": {"时间", "净增关注", "新增关注", "取消关注", "关注者总数"},
    "video": {"时间", "播放", "推荐", "喜欢", "评论", "分享", "关注"},
    "imageText": {"时间", "曝光量", "推荐", "喜欢", "评论", "分享", "新增关注"},
}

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

def parse_csv(source: Path, required: set[str]) -> tuple[list[str], list[dict]]:
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    header_index = next((index for index, row in enumerate(rows) if required.issubset(set(row))), None)
    if header_index is None:
        raise ValueError(f"{source.name} 缺少必需字段：{', '.join(sorted(required))}")
    headers = [value.strip() for value in rows[header_index]]
    records = []
    for row in rows[header_index + 1:]:
        if not any(str(value).strip() for value in row):
            continue
        records.append({
            header: (str(row[index]).strip() if header == "时间" else number(row[index] if index < len(row) else ""))
            for index, header in enumerate(headers)
        })
    if not records:
        raise ValueError(f"{source.name} 没有可发布的数据行")
    dates = [item["时间"] for item in records]
    if len(dates) != len(set(dates)):
        raise ValueError(f"{source.name} 存在重复日期")
    return headers, records

def summary(rows: list[dict]) -> dict:
    result = {}
    for key in rows[0]:
        if key == "时间":
            continue
        values = [row.get(key) for row in rows]
        numeric = [value for value in values if isinstance(value, (int, float))]
        result[key] = sum(numeric) if numeric else None
    return result

def module_from_csv(input_dir: Path, module: str, entry: dict, captured_at: str) -> dict:
    source = input_dir / entry["file"]
    if not source.is_file() or source.suffix.lower() != ".csv":
        raise ValueError(f"{module} 官方 CSV 不存在")
    columns, rows = parse_csv(source, REQUIRED_COLUMNS[module])
    labels = {"followers": "关注者增长", "video": "视频表现", "imageText": "图文表现"}
    return {
        "status": "official_export",
        "capturedAt": captured_at,
        "sourceFile": source.name,
        "columns": columns,
        "rowCount": len(rows),
        "summary": summary(rows),
        "rows": rows,
        "sheets": [{
            "name": labels[module],
            "columns": columns,
            "rowCount": len(rows),
            "rows": rows,
        }],
    }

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
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--vault-root", type=Path, required=True)
    args = parser.parse_args()
    input_dir = args.input_dir.expanduser().resolve()
    manifest = json.loads((input_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get("quality", {}).get("status") != "passed":
        raise ValueError("采集清单未通过质量门禁")
    captured_at = manifest["capturedAt"]
    modules = {}
    for module in ("followers", "video", "imageText"):
        entry = manifest.get("modules", {}).get(module, {})
        if entry.get("status") != "official_export":
            raise ValueError(f"本次没有经过验证的 {module} 官方报表")
        modules[module] = module_from_csv(input_dir, module, entry, captured_at)

    live_entry = manifest.get("modules", {}).get("live", {})
    if live_entry.get("status") == "visible_snapshot":
        snapshot = json.loads((input_dir / live_entry["file"]).read_text(encoding="utf-8"))
        lines = [str(value).strip() for value in snapshot.get("lines", []) if str(value).strip()]
        modules["live"] = {
            "status": "visible_snapshot",
            "capturedAt": captured_at,
            "sourceFile": live_entry["file"],
            "rowCount": len(lines),
            "lines": lines,
        }
    else:
        modules["live"] = {"status": "not_collected", "reason": "本次未采集直播页面快照"}

    commerce = manifest.get("modules", {}).get("commerce", {})
    modules["commerce"] = {
        "status": commerce.get("status", "unavailable_on_account"),
        "reason": commerce.get("reason", "当前账号没有可验证的带货数据"),
        "capturedAt": captured_at,
    }

    video = modules["video"]
    source_files = [modules[name]["sourceFile"] for name in ("followers", "video", "imageText")]
    coverage = {
        module: {
            "status": value["status"],
            "capturedAt": captured_at,
            "rowCount": value.get("rowCount"),
            "reason": value.get("reason"),
        }
        for module, value in modules.items()
    }
    payload = {
        "schemaVersion": 2,
        "platform": "channels",
        "capturedAt": captured_at,
        "demoMode": False,
        "sourceKind": "official-visible-surface",
        "dataQuality": {
            "status": "passed",
            "rowCount": sum(value.get("rowCount", 0) or 0 for value in modules.values()),
            "moduleCount": len(modules),
        },
        "coverage": {"modules": coverage},
        "channels": {
            "available": True,
            "sourceFile": ", ".join(source_files),
            "summary": video["summary"],
            "daily": video["rows"],
            "modules": modules,
        },
    }
    target = args.vault_root.expanduser().resolve() / "30_self_media" / "channels" / "current.json"
    atomic_json(target, payload)
    print(json.dumps({
        "status": "complete",
        "current": str(target),
        "quality": payload["dataQuality"],
        "coverage": coverage,
    }, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
