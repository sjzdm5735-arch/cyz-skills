from __future__ import annotations

import csv
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "render_main_image_report.py"

REQUIRED_FILES = [
    "主图拆解报告.html",
    "主图拆解报告.md",
    "主图样本清单.csv",
    "主图样本缩略图墙.jpg",
    "主图视觉标签明细.csv",
]

REQUIRED_HEADINGS = [
    "结论总览",
    "样本覆盖",
    "高频表达",
    "主图打法地图",
    "视觉标签矩阵",
    "视觉识别增强摘要",
    "点击缺口评分",
    "搜索页同质化风险",
    "可迁移 / 不可照搬",
    "五图序列建议",
    "主图策划 Brief",
    "设计师改图需求",
    "30 分钟改图清单",
]

REQUIRED_DETAIL_FIELDS = [
    "主体占比判断",
    "文案密度判断",
    "角标促销判断",
    "画面结构判断",
    "首图角色判断",
    "主体位置判断",
    "促销热区位置",
    "留白判断",
    "复杂度判断",
    "拼图倾向判断",
]

def make_image(path: Path, bg: tuple[int, int, int], accent: tuple[int, int, int], idx: int) -> None:
    img = Image.new("RGB", (800, 800), bg)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((150, 180, 650, 590), radius=42, fill=(245, 247, 250), outline=(210, 220, 232), width=6)
    draw.rounded_rectangle((60, 54, 250, 132), radius=18, fill=accent)
    draw.rectangle((96, 650, 704, 718), fill=(30, 42, 62))
    draw.ellipse((320, 270, 480, 430), fill=(225, 230, 238))
    draw.text((96, 662), f"TEST MAIN IMAGE {idx}", fill=(255, 255, 255))
    img.save(path, quality=90)

def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        image_dir = work / "images"
        image_dir.mkdir()
        manifest = work / "主图样本清单.csv"
        rows = []
        for idx in range(1, 7):
            image_name = f"images/sample-{idx}.jpg"
            make_image(image_dir / f"sample-{idx}.jpg", (255, 255, 255), (230, 70, 46) if idx % 2 else (34, 118, 228), idx)
            rows.append(
                {
                    "category": "测试类目",
                    "title": f"测试商品 大容量 套装 到手价 官方 {idx}",
                    "shop": f"测试店铺{idx}",
                    "price": str(19 + idx),
                    "sales": f"{idx * 100}+",
                    "image_file": image_name,
                }
            )
        with manifest.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

        out_dir = work / "out"
        subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--manifest",
                str(manifest),
                "--sample-root",
                str(work),
                "--category",
                "测试类目",
                "--output-dir",
                str(out_dir),
            ],
            check=True,
        )

        for name in REQUIRED_FILES:
            path = out_dir / name
            assert path.exists(), f"missing output file: {path}"
            assert path.stat().st_size > 0, f"empty output file: {path}"

        html = (out_dir / "主图拆解报告.html").read_text(encoding="utf-8")
        for heading in REQUIRED_HEADINGS:
            assert heading in html, f"missing heading: {heading}"
        for forbidden in ["公众号", "文章", "发布", "CodexAI"]:
            assert forbidden not in html, f"forbidden text found: {forbidden}"
        assert 'src="主图样本缩略图墙.jpg"' in html, "contact sheet should use relative src"
        assert not re.search(r"[A-Z]:\\\\", html), "html should not contain absolute Windows paths"

        with (out_dir / "主图视觉标签明细.csv").open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            assert reader.fieldnames is not None
            for field in REQUIRED_DETAIL_FIELDS:
                assert field in reader.fieldnames, f"missing detail field: {field}"
            assert len(list(reader)) == 6

    print("smoke ok")

if __name__ == "__main__":
    main()
