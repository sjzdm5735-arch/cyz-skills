#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

from openpyxl import load_workbook

def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def json_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value

def parse_workbook(source: Path) -> dict:
    workbook = load_workbook(source, read_only=True, data_only=True)
    sheets = []
    total_rows = 0
    for worksheet in workbook.worksheets:
        rows = [
            [json_value(value) for value in row]
            for row in worksheet.iter_rows(values_only=True)
            if any(value not in (None, "") for value in row)
        ]
        if not rows:
            continue
        columns = [str(value or f"column_{index + 1}") for index, value in enumerate(rows[0])]
        records = [
            {columns[index]: value for index, value in enumerate(row[: len(columns)])}
            for row in rows[1:]
        ]
        total_rows += len(records)
        sheets.append({
            "name": worksheet.title,
            "columns": columns,
            "rowCount": len(records),
            "rows": records,
        })
    if not sheets or total_rows <= 0:
        raise ValueError("小红书官方报表没有可发布的数据行")
    return {"sheets": sheets, "totalRows": total_rows}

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
    parsed = parse_workbook(source)
    captured_at = args.captured_at or iso_now()
    target = args.vault_root.expanduser().resolve() / "30_self_media" / "xiaohongshu" / "current.json"
    payload = {
        "schemaVersion": 1,
        "platform": "xiaohongshu",
        "capturedAt": captured_at,
        "demoMode": False,
        "sourceKind": "official-visible-export",
        "dataQuality": {"status": "passed", "rowCount": parsed["totalRows"]},
        "coverage": {
            "status": "account-overview",
            "sheets": [item["name"] for item in parsed["sheets"]],
            "contentAnalysis": "not_collected",
            "followers": "not_collected",
            "notes": "not_collected",
        },
        "xiaohongshu": {
            "available": True,
            "sourceFile": source.name,
            "sheets": parsed["sheets"],
        },
    }
    atomic_json(target, payload)
    print(json.dumps({"status": "complete", "current": str(target), "rows": parsed["totalRows"], "sheets": len(parsed["sheets"])}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
