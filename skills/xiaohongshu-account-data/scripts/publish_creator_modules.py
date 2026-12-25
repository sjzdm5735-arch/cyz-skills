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
    return value.isoformat() if isinstance(value, (datetime, date)) else value

def unique_columns(values) -> list[str]:
    columns, counts = [], {}
    for index, value in enumerate(values):
        base = str(value).strip() if value not in (None, "") else f"column_{index + 1}"
        counts[base] = counts.get(base, 0) + 1
        columns.append(base if counts[base] == 1 else f"{base}_{counts[base]}")
    return columns

def header_row_index(rows: list[list]) -> int:
    for index, row in enumerate(rows[:10]):
        populated = [str(value).strip() for value in row if value not in (None, "")]
        if len(populated) >= 3 and len(set(populated)) >= max(3, (len(populated) + 1) // 2):
            return index
    return 0

def parse_workbook(source: Path) -> dict:
    workbook = load_workbook(source, read_only=True, data_only=True)
    sheets, total = [], 0
    try:
        for worksheet in workbook.worksheets:
            rows = [[json_value(value) for value in row] for row in worksheet.iter_rows(values_only=True) if any(value not in (None, "") for value in row)]
            if not rows:
                continue
            header_index = header_row_index(rows)
            columns = unique_columns(rows[header_index])
            records = [{columns[index]: value for index, value in enumerate(row[:len(columns)])} for row in rows[header_index + 1:]]
            sheets.append({"name": worksheet.title, "columns": columns, "rowCount": len(records), "rows": records})
            total += len(records)
    finally:
        workbook.close()
    if not sheets or total <= 0:
        raise ValueError(f"官方报表没有可发布的数据行: {source.name}")
    return {"sheets": sheets, "rowCount": total}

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
    source_root = args.input_dir.expanduser().resolve()
    manifest = json.loads((source_root / "manifest.json").read_text(encoding="utf-8"))
    target = args.vault_root.expanduser().resolve() / "30_self_media" / "xiaohongshu" / "current.json"
    previous = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else {}
    platform = previous.get("xiaohongshu", {})
    modules = dict(platform.get("modules", {}))
    coverage, total_rows, source_files = {}, 0, []
    for module, entry in manifest.get("modules", {}).items():
        status = entry.get("status")
        if status == "official_export":
            parsed = parse_workbook(source_root / entry["file"])
            modules[module] = {"status": status, "capturedAt": manifest["capturedAt"], "sourceFile": entry["file"], **parsed}
            total_rows += parsed["rowCount"]
            source_files.append(entry["file"])
        elif status == "visible_snapshot":
            snapshot = json.loads((source_root / entry["file"]).read_text(encoding="utf-8"))
            modules[module] = {"status": status, "capturedAt": snapshot["capturedAt"], "sourceUrl": snapshot["sourceUrl"], "lines": snapshot["lines"], "rowCount": len(snapshot["lines"])}
            total_rows += len(snapshot["lines"])
        existing = modules.get(module, {})
        retained_status = existing.get("status")
        if status not in ("official_export", "visible_snapshot") and retained_status in ("official_export", "visible_snapshot"):
            total_rows += existing.get("rowCount", 0)
            if existing.get("sourceFile"):
                source_files.append(existing["sourceFile"])
            coverage[module] = {
                "status": retained_status,
                "capturedAt": existing.get("capturedAt"),
                "rowCount": existing.get("rowCount", 0),
                "lastAttemptStatus": status,
            }
        else:
            coverage[module] = {"status": status, "capturedAt": manifest["capturedAt"], "rowCount": existing.get("rowCount", 0)}
    for module in ("account", "content", "followers", "notes"):
        existing = modules.get(module)
        if module not in coverage:
            coverage[module] = {"status": existing.get("status", "not_collected") if existing else "not_collected", "capturedAt": existing.get("capturedAt") if existing else None, "rowCount": existing.get("rowCount", 0) if existing else 0}
    account = modules.get("account", {})
    payload = {
        "schemaVersion": 2, "platform": "xiaohongshu", "capturedAt": manifest.get("capturedAt") or iso_now(), "demoMode": False,
        "sourceKind": "official-visible-surface",
        "dataQuality": {"status": "passed", "rowCount": total_rows, "moduleCount": sum(1 for value in coverage.values() if value["status"] in ("official_export", "visible_snapshot"))},
        "coverage": {"modules": coverage},
        "xiaohongshu": {"available": True, "sourceFile": ", ".join(dict.fromkeys(source_files)) or platform.get("sourceFile"), "snapshotFiles": [entry.get("file") for entry in manifest.get("modules", {}).values() if entry.get("status") == "visible_snapshot" and entry.get("file")], "sheets": account.get("sheets", platform.get("sheets", [])), "modules": modules},
    }
    atomic_json(target, payload)
    print(json.dumps({"status": "complete", "current": str(target), "coverage": coverage}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
