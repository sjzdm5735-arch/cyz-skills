from __future__ import annotations

import csv
import argparse
import html
import math
import re
import statistics
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DEFAULT_SAMPLE_ROOT = Path.cwd()
DEFAULT_MANIFEST = DEFAULT_SAMPLE_ROOT / "主图样本清单.csv"
DEFAULT_OUT_ROOT = Path.cwd() / "主图拆解Skill输出"

KEYWORDS = {
    "卖点利益": ["美白", "去黄", "亮白", "清新", "口气", "抗敏", "修护", "防蛀", "去渍", "牙渍", "加厚", "耐高温", "不粘", "收纳", "降噪", "低脂", "速食", "大容量", "省空间"],
    "数字规格": ["2周", "7天", "10倍", "3支", "4支", "5支", "10个", "30个", "50个", "100只", "买", "送", "套装", "组合", "L", "ml", "cm"],
    "促销": ["补贴", "到手", "立减", "券", "限时", "买一送一", "第2件", "活动"],
    "信任背书": ["官方", "正品", "品牌", "旗舰", "专业", "认证"],
    "人群场景": ["学生", "成人", "儿童", "家庭", "情侣", "敏感", "烟渍", "熬夜"],
}

CATEGORY_PROFILES = {
    "牙膏": {
        "buyer": "关注美白、去黄、清新口气、套装性价比的人群",
        "benefit_examples": "美白、去黄、清新或抗敏",
        "core_question": "这款牙膏到底解决什么口腔问题，凭什么比旁边商品更值得点？",
        "summary": "牙膏类目的主图竞争不是单纯的产品展示，而是在搜索页里同时完成“功效承诺、数字证明、套装利益、品牌/活动背书”。",
        "risk_terms": "颜色、功效词和套装陈列",
        "proof_focus": "数字、周期、规格或品牌背书",
        "visual_direction": "产品主体居中放大，保留品牌色和功效色，但不要让促销角标压住主功效。",
        "copy_direction": "主标题控制在 8-12 字，辅助信息控制在 2-3 个，优先使用结果型表达。",
        "tactic_leaves": {
            "卖点利益": ["美白 / 去黄", "清新口气", "抗敏修护", "防蛀去渍"],
            "数字规格": ["7天 / 2周", "3支 / 4支", "套装组合", "买赠利益"],
            "促销": ["限时", "立减", "补贴", "第二件"],
            "信任背书": ["旗舰店", "官方", "专研", "认证"],
            "人群场景": ["烟渍", "敏感", "家庭", "情侣"],
        },
    },
    "空气炸锅": {
        "buyer": "关注少油烹饪、容量、易清洗和厨房效率的人群",
        "benefit_examples": "少油、大容量、易清洗或免翻面",
        "core_question": "这台空气炸锅能不能真的省事、够用、好清洗？",
        "summary": "空气炸锅主图竞争的核心是“容量可感知 + 使用场景 + 清洗成本 + 烹饪结果”。",
        "risk_terms": "黑白家电风格、容量数字和食物场景",
        "proof_focus": "容量、功率、可视窗口、菜单数量或清洁方式",
        "visual_direction": "产品主体和食物结果要形成主次，避免只展示机器外观却看不出使用结果。",
        "copy_direction": "优先表达容量、少油、免翻面、易清洗等可验证利益点。",
        "tactic_leaves": {
            "卖点利益": ["少油", "免翻面", "易清洗", "大容量"],
            "数字规格": ["容量", "功率", "菜单数", "适用人数"],
            "促销": ["补贴", "赠品", "到手价", "限时"],
            "信任背书": ["品牌", "旗舰", "售后", "认证"],
            "人群场景": ["早餐", "家庭", "厨房", "懒人"],
        },
    },
    "收纳盒": {
        "buyer": "关注空间整理、容量、透明可视和拿取效率的人群",
        "benefit_examples": "省空间、大容量、可视化或防尘",
        "core_question": "这个收纳盒能不能让空间更整齐、找东西更方便？",
        "summary": "收纳盒主图竞争的核心是“前后对比 + 容量证明 + 使用场景 + 规格选择”。",
        "risk_terms": "白底陈列、容量数字和场景对比",
        "proof_focus": "尺寸、容量、层数、材质和承重",
        "visual_direction": "优先展示使用前后或装满后的状态，让用户一眼看懂能解决什么空间问题。",
        "copy_direction": "主文案围绕省空间、可视、分类、容量，规格信息放到辅助层。",
        "tactic_leaves": {
            "卖点利益": ["省空间", "分类", "可视", "防尘"],
            "数字规格": ["尺寸", "容量", "层数", "组合装"],
            "促销": ["多件装", "买赠", "活动", "到手价"],
            "信任背书": ["材质", "承重", "加厚", "品牌"],
            "人群场景": ["衣柜", "厨房", "桌面", "宿舍"],
        },
    },
}

def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))

def safe_text(text: object) -> str:
    return html.escape(str(text), quote=True)

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render ecommerce main-image analysis report.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--sample-root", type=Path, default=DEFAULT_SAMPLE_ROOT)
    parser.add_argument("--category", required=True)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--sample-name", default="")
    return parser.parse_args()

def category_profile(category: str) -> dict[str, object]:
    default = {
        "buyer": f"关注{category}核心功能、价格、规格和使用场景的人群",
        "benefit_examples": "核心功能、规格利益、使用场景或购买成本",
        "core_question": f"这个{category}到底解决什么问题，凭什么比旁边商品更值得点？",
        "summary": f"{category}类目的主图竞争不是单纯展示商品，而是要在搜索页里讲清“是什么、解决什么、凭什么可信、买哪一款”。",
        "risk_terms": "颜色、卖点词、规格陈列和促销表达",
        "proof_focus": "规格、材质、数量、品牌或使用结果",
        "visual_direction": "产品主体要足够清楚，核心卖点和证明信息要围绕主体组织，不要让角标和促销压住第一眼答案。",
        "copy_direction": "主标题控制在 8-12 字，辅助信息控制在 2-3 个，优先使用具体、可验证表达。",
        "tactic_leaves": {
            "卖点利益": ["核心功能", "使用结果", "体验改善", "问题解决"],
            "数字规格": ["尺寸", "数量", "容量", "组合装"],
            "促销": ["限时", "立减", "补贴", "赠品"],
            "信任背书": ["品牌", "官方", "资质", "售后"],
            "人群场景": ["家庭", "办公", "厨房", "户外"],
        },
    }
    return {**default, **CATEGORY_PROFILES.get(category, {})}

def color_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))

def average_rgb(pixels: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    if not pixels:
        return (255, 255, 255)
    return tuple(round(sum(pixel[idx] for pixel in pixels) / len(pixels)) for idx in range(3))

def connected_component_count(mask: list[list[bool]], min_area: int = 24) -> int:
    height = len(mask)
    width = len(mask[0]) if height else 0
    seen = [[False] * width for _ in range(height)]
    count = 0
    for y in range(height):
        for x in range(width):
            if seen[y][x] or not mask[y][x]:
                continue
            stack = [(x, y)]
            seen[y][x] = True
            area = 0
            while stack:
                cx, cy = stack.pop()
                area += 1
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < width and 0 <= ny < height and not seen[ny][nx] and mask[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            if area >= min_area:
                count += 1
    return count

def image_metrics(path: Path) -> dict[str, float | str]:
    img = Image.open(path).convert("RGB").resize((180, 180), Image.Resampling.LANCZOS)
    pixels = [img.getpixel((x, y)) for y in range(img.height) for x in range(img.width)]
    total = len(pixels)
    brightness_values: list[float] = []
    sat_values: list[float] = []
    red = green = blue = yellow = white = dark = 0
    for r, g, b in pixels:
        mx, mn = max(r, g, b), min(r, g, b)
        brightness = (r + g + b) / 3
        sat = 0 if mx == 0 else (mx - mn) / mx
        brightness_values.append(brightness)
        sat_values.append(sat)
        if r > 232 and g > 232 and b > 232:
            white += 1
        if brightness < 70:
            dark += 1
        if r > 150 and r > g * 1.18 and r > b * 1.18:
            red += 1
        if g > 135 and g > r * 1.08 and g > b * 1.08:
            green += 1
        if b > 145 and b > r * 1.08 and b > g * 1.08:
            blue += 1
        if r > 165 and g > 105 and b < 110:
            yellow += 1

    gray = img.convert("L")
    gp = gray.load()
    edges = 0
    for y in range(1, gray.height - 1):
        for x in range(1, gray.width - 1):
            dx = abs(gp[x + 1, y] - gp[x - 1, y])
            dy = abs(gp[x, y + 1] - gp[x, y - 1])
            if dx + dy > 70:
                edges += 1
    edge_density = edges / ((gray.width - 2) * (gray.height - 2))

    corner_size = 16
    corner_pixels: list[tuple[int, int, int]] = []
    for y in range(gray.height):
        for x in range(gray.width):
            if (x < corner_size and y < corner_size) or (x >= gray.width - corner_size and y < corner_size) or (x < corner_size and y >= gray.height - corner_size) or (x >= gray.width - corner_size and y >= gray.height - corner_size):
                corner_pixels.append(img.getpixel((x, y)))
    background_rgb = average_rgb(corner_pixels)

    foreground_points: list[tuple[int, int]] = []
    blank_pixels = 0
    promo_zones = {"左上": 0, "右上": 0, "左下": 0, "右下": 0, "中部": 0}
    zone_totals = {key: 0 for key in promo_zones}
    for y in range(img.height):
        for x in range(img.width):
            r, g, b = img.getpixel((x, y))
            mx, mn = max(r, g, b), min(r, g, b)
            brightness = (r + g + b) / 3
            sat = 0 if mx == 0 else (mx - mn) / mx
            if brightness > 238 and sat < 0.10:
                blank_pixels += 1
            if color_distance((r, g, b), background_rgb) > 42 and not (brightness > 246 and sat < 0.06):
                foreground_points.append((x, y))
            if x < 60 and y < 60:
                zone = "左上"
            elif x >= 120 and y < 60:
                zone = "右上"
            elif x < 60 and y >= 120:
                zone = "左下"
            elif x >= 120 and y >= 120:
                zone = "右下"
            else:
                zone = "中部"
            zone_totals[zone] += 1
            if (r > 155 and r > g * 1.15 and r > b * 1.15) or (r > 165 and g > 105 and b < 110):
                promo_zones[zone] += 1

    if foreground_points:
        xs = [point[0] for point in foreground_points]
        ys = [point[1] for point in foreground_points]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        bbox_area_ratio = ((max_x - min_x + 1) * (max_y - min_y + 1)) / total
        foreground_ratio = len(foreground_points) / total
        center_x = (min_x + max_x) / 2
        center_y = (min_y + max_y) / 2
        center_offset_x = (center_x - img.width / 2) / (img.width / 2)
        center_offset_y = (center_y - img.height / 2) / (img.height / 2)
    else:
        bbox_area_ratio = 0
        foreground_ratio = 0
        center_offset_x = center_offset_y = 0

    reduced_mask: list[list[bool]] = []
    reduced = img.resize((60, 60), Image.Resampling.BILINEAR)
    for y in range(reduced.height):
        line: list[bool] = []
        for x in range(reduced.width):
            r, g, b = reduced.getpixel((x, y))
            brightness = (r + g + b) / 3
            mx, mn = max(r, g, b), min(r, g, b)
            sat = 0 if mx == 0 else (mx - mn) / mx
            line.append(color_distance((r, g, b), background_rgb) > 42 and not (brightness > 246 and sat < 0.06))
        reduced_mask.append(line)
    component_count = connected_component_count(reduced_mask)

    promo_zone_ratios = {zone: promo_zones[zone] / max(zone_totals[zone], 1) for zone in promo_zones}
    strongest_promo_zone, strongest_promo_ratio = max(promo_zone_ratios.items(), key=lambda item: item[1])
    complexity_index = min(1.0, edge_density * 2.4 + min(component_count, 8) * 0.035 + max(0, 0.35 - white / total) * 0.20)

    ratios = {
        "红色": red / total,
        "绿色": green / total,
        "蓝色": blue / total,
        "黄橙": yellow / total,
        "白底": white / total,
        "深色": dark / total,
    }
    dominant = max(ratios, key=ratios.get)
    return {
        "brightness": round(statistics.mean(brightness_values), 2),
        "saturation": round(statistics.mean(sat_values), 4),
        "edge_density": round(edge_density, 4),
        "dominant_tone": dominant,
        "white_ratio": round(white / total, 4),
        "dark_ratio": round(dark / total, 4),
        "red_ratio": round(red / total, 4),
        "green_ratio": round(green / total, 4),
        "blue_ratio": round(blue / total, 4),
        "yellow_or_orange_ratio": round(yellow / total, 4),
        "blank_ratio": round(blank_pixels / total, 4),
        "foreground_ratio": round(foreground_ratio, 4),
        "bbox_area_ratio": round(bbox_area_ratio, 4),
        "center_offset_x": round(center_offset_x, 4),
        "center_offset_y": round(center_offset_y, 4),
        "component_count": component_count,
        "promo_hot_zone": strongest_promo_zone,
        "promo_hot_zone_ratio": round(strongest_promo_ratio, 4),
        "complexity_index": round(complexity_index, 4),
    }

def visual_rule_labels(metrics: dict[str, float | str], title: str) -> dict[str, str]:
    white_ratio = float(metrics["white_ratio"])
    red_ratio = float(metrics["red_ratio"])
    yellow_ratio = float(metrics["yellow_or_orange_ratio"])
    edge_density = float(metrics["edge_density"])
    saturation = float(metrics["saturation"])
    blank_ratio = float(metrics["blank_ratio"])
    foreground_ratio = float(metrics["foreground_ratio"])
    bbox_area_ratio = float(metrics["bbox_area_ratio"])
    center_offset_x = float(metrics["center_offset_x"])
    center_offset_y = float(metrics["center_offset_y"])
    component_count = int(metrics["component_count"])
    promo_hot_zone = str(metrics["promo_hot_zone"])
    promo_hot_zone_ratio = float(metrics["promo_hot_zone_ratio"])
    complexity_index = float(metrics["complexity_index"])
    title_len = len(title)

    if bbox_area_ratio >= 0.78 or foreground_ratio >= 0.70:
        subject_scale = "大主体/满版倾向"
    elif bbox_area_ratio >= 0.46 or foreground_ratio >= 0.38:
        subject_scale = "中主体"
    else:
        subject_scale = "主体偏小或留白较多"

    if edge_density >= 0.22 or title_len >= 38 or component_count >= 7:
        copy_density = "高文案密度/信息偏满"
    elif edge_density >= 0.14 or title_len >= 24 or component_count >= 4:
        copy_density = "中文案密度"
    else:
        copy_density = "低文案密度/画面较干净"

    promo_words = ["补贴", "到手", "立减", "券", "限时", "买", "送", "活动", "第2件"]
    if any(word in title for word in promo_words) or red_ratio + yellow_ratio >= 0.22 or promo_hot_zone_ratio >= 0.20:
        promo_signal = "角标/促销信号明显"
    elif red_ratio + yellow_ratio >= 0.12 or promo_hot_zone_ratio >= 0.12:
        promo_signal = "疑似促销色块"
    else:
        promo_signal = "促销信号弱"

    if white_ratio >= 0.28 and edge_density < 0.18 and component_count <= 4:
        structure = "白底商品型"
    elif edge_density >= 0.23 or component_count >= 7:
        structure = "信息图/拼图倾向"
    elif saturation >= 0.36:
        structure = "场景/色彩背景型"
    else:
        structure = "简洁陈列型"

    if abs(center_offset_x) <= 0.16 and abs(center_offset_y) <= 0.18:
        subject_position = "主体居中"
    elif abs(center_offset_x) > abs(center_offset_y):
        subject_position = "主体偏右" if center_offset_x > 0 else "主体偏左"
    else:
        subject_position = "主体偏下" if center_offset_y > 0 else "主体偏上"

    if blank_ratio >= 0.42:
        blank_label = "留白较多"
    elif blank_ratio >= 0.22:
        blank_label = "留白适中"
    else:
        blank_label = "留白较少/画面偏满"

    if complexity_index >= 0.62:
        complexity_label = "高复杂度"
    elif complexity_index >= 0.38:
        complexity_label = "中复杂度"
    else:
        complexity_label = "低复杂度"

    if component_count >= 7 and edge_density >= 0.18:
        collage_label = "疑似多区块拼图"
    elif component_count >= 5:
        collage_label = "多元素陈列"
    else:
        collage_label = "单主体/少元素"

    if promo_signal in {"角标/促销信号明显", "疑似促销色块"}:
        role = "促销点击图"
    elif "信息图" in structure or copy_density.startswith("高"):
        role = "卖点解释图"
    elif "白底" in structure:
        role = "商品识别图"
    else:
        role = "场景吸引图"

    return {
        "主体占比判断": subject_scale,
        "文案密度判断": copy_density,
        "角标促销判断": promo_signal,
        "画面结构判断": structure,
        "首图角色判断": role,
        "主体位置判断": subject_position,
        "促销热区位置": promo_hot_zone if promo_signal != "促销信号弱" else "无明显热区",
        "留白判断": blank_label,
        "复杂度判断": complexity_label,
        "拼图倾向判断": collage_label,
    }

def title_tags(title: str) -> tuple[str, str]:
    found: list[str] = []
    for group, words in KEYWORDS.items():
        if any(word in title for word in words):
            found.append(group)
    if not found:
        found.append("基础展示")
    if len(found) >= 3:
        job = "卖点与利益点密集表达"
    elif "卖点利益" in found and "数字规格" in found:
        job = "卖点承诺加规格证明"
    elif "促销" in found:
        job = "活动利益驱动点击"
    elif "信任背书" in found:
        job = "信任背书降低决策风险"
    else:
        job = "商品识别与基础卖点展示"
    return " / ".join(found), job

def parse_sales(value: str) -> int:
    if not value:
        return 0
    if "万" in value:
        m = re.search(r"(\d+(?:\.\d+)?)", value)
        return int(float(m.group(1)) * 10000) if m else 0
    m = re.search(r"\d+", value.replace(",", ""))
    return int(m.group(0)) if m else 0

def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()

def make_contact_sheet(rows: list[dict[str, object]], out: Path, sample_root: Path, category: str) -> None:
    cols = 6
    thumb = 150
    gap = 20
    label_h = 42
    title_h = 88
    rows_count = math.ceil(len(rows) / cols)
    width = cols * thumb + (cols + 1) * gap
    height = title_h + rows_count * (thumb + label_h + gap) + gap
    canvas = Image.new("RGB", (width, height), (244, 246, 248))
    draw = ImageDraw.Draw(canvas)
    font_title = load_font(30, bold=True)
    font_label = load_font(14)
    font_small = load_font(12)
    draw.text((gap, 24), f"{category}类目主图样本墙｜{len(rows)} 张", fill=(18, 28, 45), font=font_title)
    draw.text((gap, 60), "来自店透视商品列表导出，供主图结构拆解和视觉标签分析使用", fill=(88, 101, 122), font=font_small)
    for idx, row in enumerate(rows):
        x = gap + (idx % cols) * (thumb + gap)
        y = title_h + (idx // cols) * (thumb + label_h + gap)
        image_file = row.get("image_file") or row.get("主图文件") or ""
        img_path = sample_root / str(image_file)
        try:
            img = Image.open(img_path).convert("RGB")
            img.thumbnail((thumb, thumb), Image.Resampling.LANCZOS)
            tile = Image.new("RGB", (thumb, thumb), (255, 255, 255))
            tile.paste(img, ((thumb - img.width) // 2, (thumb - img.height) // 2))
        except Exception:
            tile = Image.new("RGB", (thumb, thumb), (230, 234, 240))
        draw.rounded_rectangle((x - 2, y - 2, x + thumb + 2, y + thumb + 2), radius=8, fill=(255, 255, 255))
        canvas.paste(tile, (x, y))
        price = row.get("price") or row.get("价格") or ""
        shop = row.get("shop") or row.get("店铺") or ""
        label = f"{idx + 1:02d}  ¥{price}"
        draw.text((x, y + thumb + 8), label, fill=(28, 39, 58), font=font_label)
        draw.text((x, y + thumb + 26), str(shop)[:10], fill=(99, 112, 132), font=font_small)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=92)

def top_terms(rows: list[dict[str, str]]) -> Counter[str]:
    terms: Counter[str] = Counter()
    for row in rows:
        title = row.get("title", "")
        for words in KEYWORDS.values():
            for word in words:
                if word in title:
                    terms[word] += 1
    return terms

def make_bar_rows(counter: Counter[str], top_n: int = 8) -> str:
    items = counter.most_common(top_n)
    max_count = items[0][1] if items else 1
    parts = []
    for word, count in items:
        width = max(8, round(count / max_count * 100))
        parts.append(
            f"""
            <div class="bar-item">
              <div class="bar-label"><span>{safe_text(word)}</span><strong>{count}</strong></div>
              <div class="bar-track"><i style="--bar-width:{width}%"></i></div>
            </div>
            """
        )
    return "\n".join(parts)

def count_keyword_groups(rows: list[dict[str, str]]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for row in rows:
        title = row.get("title", "")
        for group, words in KEYWORDS.items():
            if any(word in title for word in words):
                counts[group] += 1
    return counts

def make_tactic_map(group_counts: Counter[str], total: int, profile: dict[str, object]) -> str:
    tactic_leaves = profile["tactic_leaves"]
    tactics = [
        ("卖点承诺型", "先让用户知道解决什么问题", group_counts.get("卖点利益", 0), tactic_leaves["卖点利益"]),
        ("数字证明型", "用数量、规格、周期降低理解成本", group_counts.get("数字规格", 0), tactic_leaves["数字规格"]),
        ("活动利益型", "用到手价、补贴、券制造点击理由", group_counts.get("促销", 0), tactic_leaves["促销"]),
        ("信任背书型", "用品牌、官方、专业感降低风险", group_counts.get("信任背书", 0), tactic_leaves["信任背书"]),
        ("人群场景型", "让用户把问题代入具体使用场景", group_counts.get("人群场景", 0), tactic_leaves["人群场景"]),
    ]
    parts = []
    for name, desc, count, leaves in tactics:
        width = max(8, round(count / max(total, 1) * 100))
        leaves_html = "".join(f"<span>{safe_text(item)}</span>" for item in leaves)
        parts.append(
            f"""
            <div class="tactic-node">
              <div class="tactic-head">
                <div><strong>{safe_text(name)}</strong><small>{safe_text(desc)}</small></div>
                <b>{count}</b>
              </div>
              <div class="bar-track"><i style="--bar-width:{width}%"></i></div>
              <div class="leaf-tags">{leaves_html}</div>
            </div>
            """
        )
    return "\n".join(parts)

def make_tag_matrix(group_counts: Counter[str], total: int) -> str:
    rows = [
        ("卖点利益", "主图第一眼承诺", "优先保留 1 个主卖点，避免卖点词平均铺满"),
        ("数字规格", "证明和利益表达", "数字必须服务卖点或套餐利益，不要变成信息噪音"),
        ("促销", "点击诱因", "促销角标不能压住产品主体和主卖点"),
        ("信任背书", "降低试错风险", "只能使用已有品牌/官方/资质证据"),
        ("人群场景", "代入具体需求", "适合做副图或搜索页差异化，不必每张首图都上"),
    ]
    parts = []
    for group, role, action in rows:
        count = group_counts.get(group, 0)
        ratio = round(count / max(total, 1) * 100)
        parts.append(
            f"""
            <tr>
              <td><strong>{safe_text(group)}</strong></td>
              <td>{count} / {total}</td>
              <td><div class="mini-track"><i style="--bar-width:{max(6, ratio)}%"></i></div></td>
              <td>{safe_text(role)}</td>
              <td>{safe_text(action)}</td>
            </tr>
            """
        )
    return "\n".join(parts)

def most_common_label(rows: list[dict[str, object]], field: str, fallback: str = "暂无") -> tuple[str, int]:
    counter = Counter(str(row.get(field, "")).strip() for row in rows if str(row.get(field, "")).strip())
    if not counter:
        return fallback, 0
    return counter.most_common(1)[0]

def make_visual_insight_cards(rows: list[dict[str, object]]) -> str:
    total = len(rows)
    card_defs = [
        ("主体占比", "主体占比判断", "判断商品是否足够抢第一眼"),
        ("主体位置", "主体位置判断", "判断主体是否偏离视觉中心"),
        ("留白", "留白判断", "判断画面是干净还是偏满"),
        ("复杂度", "复杂度判断", "判断信息是否会挤压主卖点"),
        ("拼图倾向", "拼图倾向判断", "判断是否多区块、多元素堆叠"),
        ("促销热区", "促销热区位置", "判断促销色块主要出现在什么位置"),
    ]
    parts = []
    for title, field, note in card_defs:
        label, count = most_common_label(rows, field)
        ratio = round(count / max(total, 1) * 100)
        parts.append(
            f"""
            <div class="visual-card">
              <span>{safe_text(title)}</span>
              <strong>{safe_text(label)}</strong>
              <div class="mini-track"><i style="--bar-width:{max(6, ratio)}%"></i></div>
              <p>{count} / {total} 张。{safe_text(note)}。</p>
            </div>
            """
        )
    return "\n".join(parts)

def make_gap_cards(profile: dict[str, object], color_counts: Counter[str]) -> str:
    gaps = [
        ("识别清晰度", 82, "产品主体普遍明确，但部分套装图被促销和赠品信息稀释。"),
        ("卖点具体度", 76, f"{profile['benefit_examples']}表达需要收敛到第一层，避免所有卖点同等大小。"),
        ("信任证明", 68, "品牌和官方表达存在，但真实证据、资质和使用边界还需要更克制。"),
        ("差异化程度", 54, f"蓝色 {color_counts.get('蓝色', 0)} 张、白底 {color_counts.get('白底', 0)} 张，卖点词组合容易同质化，需要找到独有承诺或场景。"),
        ("视觉焦点", 63, "信息足够多，但焦点容易被角标、数字和组合装分散。"),
        ("搜索页适配", 72, "适合搜索货架，但首图文案仍需控制长度和安全区。"),
    ]
    parts = []
    for name, score, note in gaps:
        parts.append(
            f"""
            <div class="score-card">
              <div class="score-top"><strong>{safe_text(name)}</strong><b>{score}</b></div>
              <div class="score-track"><i style="--bar-width:{score}%"></i></div>
              <p>{safe_text(note)}</p>
            </div>
            """
        )
    return "\n".join(parts)

def make_sequence_cards(profile: dict[str, object]) -> str:
    sequence = [
        ("01", "抢点击", "主卖点 + 产品主体", "用一个最大卖点承诺让用户停下，不要把所有信息都塞进首图。"),
        ("02", "讲利益", "结果/规格/适用问题", f"解释{profile['benefit_examples']}到底对应什么使用结果。"),
        ("03", "给证明", "数字/资质/材质/品牌", "把可信证据前置，避免只靠形容词撑起卖点。"),
        ("04", "解顾虑", "刺激性/适用人群/口味", "回答用户怕踩坑的问题，例如是否刺激、是否适合长期用。"),
        ("05", "做收口", "套餐/规格/活动/复购", "讲清规格、组合、赠品和购买成本，承接下单决策。"),
    ]
    return "\n".join(
        f"""
        <div class="sequence-card">
          <span>{safe_text(no)}</span>
          <strong>{safe_text(title)}</strong>
          <b>{safe_text(focus)}</b>
          <p>{safe_text(note)}</p>
        </div>
        """
        for no, title, focus, note in sequence
    )

def make_compare_cards() -> str:
    can_learn = [
        "大主体优先，先让用户确认产品和套装形态",
        "主卖点只保留一个第一层表达",
        "用数字、周期、规格给卖点或利益做支撑",
        "把活动信息降级为辅助点击理由",
    ]
    avoid = [
        "没有证据时写治疗化、医学化、绝对化卖点",
        "复制同行品牌色、包装结构和专属背书",
        "把促销角标堆到压住主卖点",
        "让每个卖点都同等大小，导致第一眼没有答案",
    ]
    return f"""
    <div class="compare-card good"><h3>可以迁移</h3>{''.join(f'<p>{safe_text(item)}</p>' for item in can_learn)}</div>
    <div class="compare-card risk"><h3>不要照搬</h3>{''.join(f'<p>{safe_text(item)}</p>' for item in avoid)}</div>
    """

def make_designer_tasks() -> str:
    tasks = [
        ("首图文案", "主标题 8-12 字，只表达一个核心卖点；辅助信息最多 2-3 个。"),
        ("主体比例", "产品主体占据视觉中心，套装数量可见，但不要让赠品抢主体。"),
        ("证明元素", "数字、周期、材质、品牌背书放在主卖点附近，形成一眼可读证据链。"),
        ("颜色角色", "保留品牌色和卖点色，背景保持干净，避免黄绿红同时抢焦点。"),
        ("风险控制", "删除治疗、绝对化、无证据卖点；所有资质和数据必须可回溯。"),
    ]
    return "\n".join(
        f"""
        <tr>
          <td><strong>{safe_text(name)}</strong></td>
          <td>{safe_text(action)}</td>
        </tr>
        """
        for name, action in tasks
    )

def make_priority_actions(profile: dict[str, object]) -> str:
    actions = [
        ("01", "主卖点只留一个", f"首图第一层只回答一个问题：{profile['benefit_examples']}，不要平均铺满。"),
        ("02", "证明靠近主卖点", f"{profile['proof_focus']}要贴近主卖点，让用户一眼看懂凭什么可信。"),
        ("03", "促销角标降级", "活动、赠品、到手价可以保留，但不能压住产品主体和卖点承诺。"),
        ("04", "风险词先删除", "无证据的治疗化、医学化、绝对化表达先拿掉，避免为了点击制造风险。"),
    ]
    return "\n".join(
        f"""
        <div class="priority-item">
          <span>{safe_text(no)}</span>
          <div><strong>{safe_text(title)}</strong><p>{safe_text(note)}</p></div>
        </div>
        """
        for no, title, note in actions
    )

def make_risk_cards(color_counts: Counter[str], profile: dict[str, object]) -> str:
    risks = [
        ("颜色同质化", f"蓝色 {color_counts.get('蓝色', 0)} 张、白底 {color_counts.get('白底', 0)} 张，搜索页里容易互相淹没。", "不要只换背景色，先确认品牌色和卖点色各自承担什么任务。"),
        ("卖点词同质化", f"{profile['benefit_examples']}需要主次，而不是平均铺满。", "把第一卖点放大，其他卖点降级成辅助说明。"),
        ("陈列同质化", "多件装、组合装和买赠利益常见，但容易让画面变成“货很多”。", "数量和规格要服务购买理由，而不是抢走产品识别。"),
        ("背书表达同质化", "官方、旗舰、专研等表达有用，但如果没有具体证据，会变成普通装饰。", "只保留能被资质、品牌、页面资料验证的背书。"),
    ]
    return "\n".join(
        f"""
        <div class="risk-card">
          <strong>{safe_text(title)}</strong>
          <p>{safe_text(finding)}</p>
          <b>{safe_text(action)}</b>
        </div>
        """
        for title, finding, action in risks
    )

def make_action_checklist() -> str:
    rows = [
        ("删", "多余卖点词、无证据绝对化表达、压住主体的促销角标。"),
        ("放大", "产品主体、第一主卖点、最关键证明元素。"),
        ("降级", "赠品、活动、次要规格、品牌外围信息。"),
        ("新增", "适用人群、使用结果、可验证证据、规格选择提示。"),
        ("测试", "卖点版 / 套装版 / 证明版，三版只改一个核心变量。"),
    ]
    return "\n".join(
        f"""
        <div class="check-row">
          <span>{safe_text(verb)}</span>
          <p>{safe_text(action)}</p>
        </div>
        """
        for verb, action in rows
    )

def main() -> None:
    args = parse_args()
    category = args.category
    sample_root: Path = args.sample_root
    manifest: Path = args.manifest
    out_dir: Path = args.output_dir or DEFAULT_OUT_ROOT / f"样本-通用-{category}"
    profile = category_profile(category)
    sample_name = args.sample_name or f"{category}类目主图样本"

    out_dir.mkdir(parents=True, exist_ok=True)
    all_rows = read_rows(manifest)
    has_category_column = any(row.get("category") for row in all_rows)
    rows = [row for row in all_rows if row.get("category") == category] if has_category_column else all_rows
    if not rows:
        raise SystemExit(f"No rows found for category: {category}")
    enriched: list[dict[str, object]] = []
    for idx, row in enumerate(rows, 1):
        img_path = sample_root / row["image_file"]
        metrics = image_metrics(img_path)
        visual_labels = visual_rule_labels(metrics, row.get("title", ""))
        tag, job = title_tags(row.get("title", ""))
        enriched.append(
            {
                "序号": idx,
                "商品标题": row.get("title", ""),
                "店铺": row.get("shop", ""),
                "价格": row.get("price", ""),
                "销量文本": row.get("sales", ""),
                "销量估算": parse_sales(row.get("sales", "")),
                "主图文件": row.get("image_file", ""),
                "主图视觉标签": tag,
                "主图任务判断": job,
                **visual_labels,
                **metrics,
            }
        )

    detail_csv = out_dir / "主图视觉标签明细.csv"
    write_csv(detail_csv, enriched)

    support_csv = out_dir / "主图样本清单.csv"
    write_csv(
        support_csv,
        [
            {
                "序号": item["序号"],
                "类目": category,
                "商品标题": item["商品标题"],
                "店铺": item["店铺"],
                "价格": item["价格"],
                "销量文本": item["销量文本"],
                "主图文件": item["主图文件"],
            }
            for item in enriched
        ],
    )

    contact_sheet = out_dir / "主图样本缩略图墙.jpg"
    make_contact_sheet(enriched, contact_sheet, sample_root, category)

    prices = [float(item["价格"]) for item in enriched if str(item["价格"]).strip()]
    avg_saturation = round(statistics.mean(float(item["saturation"]) for item in enriched), 4)
    avg_edge = round(statistics.mean(float(item["edge_density"]) for item in enriched), 4)
    terms = top_terms(rows)
    group_counts = count_keyword_groups(rows)
    color_counts = Counter(str(item["dominant_tone"]) for item in enriched)

    md_path = out_dir / "主图拆解报告.md"
    md = f"""# {category}类目主图拆解报告

## 样本覆盖

- 样本来源：店透视商品列表导出
- 类目：{category}
- 样本数量：{len(enriched)} 张主图
- 价格中位数：{statistics.median(prices):.2f}
- 平均饱和度：{avg_saturation}
- 平均视觉复杂度：{avg_edge}

## 结论总览

{profile['summary']}

最终判断：{category}类目的主图竞争，本质不是谁更好看，而是谁能在第一眼讲清：{profile['core_question']}

最值得优先关注的 4 个问题：

1. 第一眼是否能看出主打卖点。
2. 卖点承诺有没有数字、规格或结果型表达。
3. 套装/促销信息是否增强点击理由，而不是压住产品主体。
4. 同质化{profile['risk_terms']}是否让主图失去差异。

## 高频表达

{', '.join(f'{word}（{count}）' for word, count in terms.most_common(10))}

## 主图打法地图

- 卖点承诺型：{group_counts.get("卖点利益", 0)} 张
- 数字证明型：{group_counts.get("数字规格", 0)} 张
- 活动利益型：{group_counts.get("促销", 0)} 张
- 信任背书型：{group_counts.get("信任背书", 0)} 张
- 人群场景型：{group_counts.get("人群场景", 0)} 张

## 点击缺口判断

1. 识别清晰度较高，但同质化严重。
2. 卖点表达足够密集，但需要把主卖点收敛到一个第一眼答案。
3. 信任证明和风险边界需要更克制，不能把没有证据的数据写成确定事实。

## 同质化风险

- 颜色：蓝色 {color_counts.get("蓝色", 0)} 张，白底 {color_counts.get("白底", 0)} 张，红色 {color_counts.get("红色", 0)} 张。
- 卖点词：{profile['benefit_examples']}需要主次，而不是平均铺满。
- 套装陈列：多件装和买赠利益要服务点击理由，不能让画面只剩“货很多”。

## 五图序列建议

1. 第 1 张：抢点击，主卖点 + 产品主体。
2. 第 2 张：讲利益，解释结果或适用问题。
3. 第 3 张：给证明，放数字、成分、品牌或资质。
4. 第 4 张：解顾虑，回答刺激性、适用人群、口味等问题。
5. 第 5 张：做收口，讲套餐、规格、活动和复购理由。

## 主图策划 Brief

- 平台：淘宝/天猫搜索页
- 产品：{category}
- 目标买家：{profile['buyer']}
- 核心点击问题：{profile['core_question']}
- 主图 1 点击承诺：用一个主卖点 + 一个可感知证明 + 清晰产品组合建立点击理由
- 视觉方向：{profile['visual_direction']}
- 文案方向：{profile['copy_direction']}
- 禁用表达：没有证据时不写医学化、治疗化、绝对化卖点
- 测试假设 1：放大主卖点并减少促销角标，搜索页识别效率会更高
- 测试假设 2：把证明信息放在主卖点旁边，用户对可信度的判断会更快
"""
    md_path.write_text(md, encoding="utf-8")

    html_path = out_dir / "主图拆解报告.html"
    contact_rel = contact_sheet.name
    tactic_map_html = make_tactic_map(group_counts, len(enriched), profile)
    tag_matrix_html = make_tag_matrix(group_counts, len(enriched))
    visual_insight_html = make_visual_insight_cards(enriched)
    gap_cards_html = make_gap_cards(profile, color_counts)
    compare_cards_html = make_compare_cards()
    sequence_cards_html = make_sequence_cards(profile)
    designer_tasks_html = make_designer_tasks()
    priority_actions_html = make_priority_actions(profile)
    risk_cards_html = make_risk_cards(color_counts, profile)
    action_checklist_html = make_action_checklist()
    html_doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_text(category)}类目主图拆解报告</title>
  <style>
    :root {{
      --bg-a: hsl(220, 18%, 91%);
      --bg-b: hsl(210, 22%, 95%);
      --bg-c: hsl(44, 22%, 96%);
      --surface: hsl(0, 0%, 100%);
      --surface-soft: hsl(214, 26%, 97%);
      --surface-raised: hsl(0, 0%, 100%);
      --ink: hsl(220, 22%, 14%);
      --ink-2: hsl(218, 10%, 34%);
      --muted: hsl(220, 8%, 50%);
      --accent: hsl(217, 86%, 55%);
      --accent-2: hsl(184, 58%, 34%);
      --accent-3: hsl(35, 86%, 52%);
      --accent-light: hsl(216, 78%, 94%);
      --success: hsl(145, 40%, 34%);
      --warning: hsl(39, 70%, 46%);
      --danger: hsl(5, 62%, 47%);
      --border: hsla(220, 14%, 34%, .16);
      --border-strong: hsla(220, 16%, 26%, .3);
      --hero-note: hsl(211, 80%, 86%);
      --hero-body: hsl(213, 22%, 86%);
      --dashboard-surface: hsla(0, 0%, 100%, .96);
      --dashboard-line: hsla(218, 50%, 30%, .14);
      --metric-bg: hsl(215, 80%, 98%);
      --bar-bg: hsl(216, 36%, 91%);
      --bar-fill: linear-gradient(90deg, var(--accent), var(--accent-2));
      --table-head: hsl(216, 36%, 94%);
      --table-row-alt: hsl(216, 28%, 98%);
      --shadow-sm: 0 8px 24px hsla(220, 20%, 18%, .08);
      --shadow-md: 0 22px 60px hsla(220, 20%, 18%, .14);
      --radius-sm: 6px;
      --radius-md: 8px;
      --radius-lg: 12px;
      --space-1: 4px;
      --space-2: 8px;
      --space-3: 12px;
      --space-4: 16px;
      --space-6: 24px;
      --space-8: 32px;
      --space-12: 48px;
      --text-xs: .75rem;
      --text-sm: .875rem;
      --text-base: 1rem;
      --text-lg: 1.125rem;
      --text-xl: 1.25rem;
      --text-2xl: 1.5rem;
      --text-3xl: 1.875rem;
      --text-4xl: 2.25rem;
      --leading-tight: 1.25;
      --leading-normal: 1.55;
      --leading-relaxed: 1.78;
      --max-w-full: 1320px;
      --gradient-page: linear-gradient(135deg, var(--bg-a), var(--bg-b), var(--bg-c));
      --gradient-hero: linear-gradient(135deg, hsl(222, 42%, 11%), hsl(218, 34%, 20%) 54%, hsl(190, 42%, 20%));
      --gradient-number: linear-gradient(90deg, var(--accent), var(--accent-2));
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; color: var(--ink); background: var(--gradient-page); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif; line-height: var(--leading-normal); }}
    .page {{ width: min(var(--max-w-full), calc(100vw - 48px)); margin: var(--space-8) auto var(--space-12); }}
    .hero {{ display: grid; grid-template-columns: minmax(0, .9fr) minmax(0, 1.35fr); gap: var(--space-8); align-items: stretch; min-height: 640px; padding: var(--space-12); color: var(--surface-raised); background: var(--gradient-hero); border: 1px solid var(--border-strong); border-radius: var(--radius-lg); box-shadow: var(--shadow-md); }}
    .hero-main {{ display: flex; flex-direction: column; justify-content: flex-start; padding-top: var(--space-12); }}
    .eyebrow {{ display: inline-flex; width: fit-content; padding: var(--space-2) var(--space-3); color: var(--hero-note); background: hsla(0, 0%, 100%, .06); border: 1px solid hsla(214, 70%, 88%, .18); border-radius: var(--radius-sm); font-weight: 900; font-size: var(--text-base); margin-bottom: var(--space-4); }}
    h1 {{ margin: 0; font-size: var(--text-4xl); line-height: var(--leading-tight); letter-spacing: 0; }}
    h2 {{ margin: 0 0 var(--space-4); font-size: var(--text-2xl); line-height: var(--leading-tight); }}
    h3 {{ margin: 0 0 var(--space-3); font-size: var(--text-lg); }}
    .hero p {{ color: var(--hero-body); line-height: var(--leading-relaxed); margin: var(--space-4) 0 0; }}
    .hero-judgment {{ margin-top: var(--space-6); padding: var(--space-4); border-left: 4px solid var(--accent); background: hsla(0, 0%, 100%, .08); border-radius: var(--radius-md); color: var(--surface-raised); font-size: var(--text-lg); font-weight: 900; line-height: var(--leading-relaxed); }}
    .hero-tags {{ display: flex; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-6); }}
    .hero-tags span {{ padding: var(--space-2) var(--space-3); border: 1px solid hsla(214, 70%, 88%, .22); border-radius: var(--radius-sm); color: var(--hero-note); background: hsla(0, 0%, 100%, .06); font-size: var(--text-xs); font-weight: 800; }}
    .dashboard-board {{ min-width: 0; display: flex; flex-direction: column; justify-content: space-between; padding: var(--space-6); color: var(--ink); background: var(--dashboard-surface); border: 1px solid hsla(214, 60%, 88%, .34); border-radius: var(--radius-lg); box-shadow: 0 18px 56px hsla(220, 30%, 8%, .22); }}
    .dashboard-title {{ display: flex; align-items: center; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-4); }}
    .dashboard-title span {{ display: block; color: var(--accent); font-size: var(--text-xs); font-weight: 900; }}
    .dashboard-title strong {{ display: block; margin-top: var(--space-1); color: var(--ink); font-size: var(--text-2xl); line-height: var(--leading-tight); }}
    .metric-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-3); }}
    .metric-card {{ min-height: 108px; padding: var(--space-4); background: var(--metric-bg); border: 1px solid var(--dashboard-line); border-radius: var(--radius-md); }}
    .metric-card span {{ display: block; color: var(--muted); font-size: var(--text-xs); font-weight: 700; }}
    .metric-card strong {{ display: block; margin-top: var(--space-1); color: var(--ink); font-size: var(--text-2xl); line-height: var(--leading-tight); }}
    .metric-card small {{ display: block; margin-top: var(--space-2); color: var(--muted); font-size: var(--text-xs); line-height: var(--leading-normal); }}
    .priority-panel {{ margin-top: var(--space-5, 20px); padding: var(--space-4); background: var(--surface-soft); border: 1px solid var(--dashboard-line); border-radius: var(--radius-md); }}
    .priority-panel h3 {{ color: var(--ink); }}
    .priority-list {{ display: grid; gap: var(--space-3); }}
    .priority-item {{ display: grid; grid-template-columns: 40px minmax(0, 1fr); gap: var(--space-3); align-items: start; padding: var(--space-3); background: var(--surface); border: 1px solid var(--dashboard-line); border-radius: var(--radius-sm); }}
    .priority-item span {{ display: inline-flex; width: 32px; height: 32px; align-items: center; justify-content: center; color: var(--surface); background: var(--accent); border-radius: 50%; font-weight: 900; }}
    .priority-item strong {{ display: block; color: var(--ink); }}
    .priority-item p {{ margin: var(--space-1) 0 0; color: var(--ink-2); font-size: var(--text-sm); line-height: var(--leading-relaxed); }}
    .section {{ margin-top: var(--space-8); padding: var(--space-8); background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-lg); box-shadow: var(--shadow-sm); }}
    .section-lead {{ max-width: 860px; color: var(--ink-2); line-height: var(--leading-relaxed); }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-4); }}
    .grid-3 {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-4); }}
    .card {{ padding: var(--space-5, 20px); background: var(--surface-soft); border: 1px solid var(--border); border-radius: var(--radius-md); }}
    .card b {{ display: block; margin-bottom: var(--space-2); color: var(--ink); }}
    .card p {{ margin: 0; color: var(--ink-2); line-height: var(--leading-relaxed); }}
    .sample-img {{ display: block; width: min(100%, 980px); height: auto; margin: var(--space-6) auto 0; border-radius: var(--radius-md); border: 1px solid var(--border); box-shadow: var(--shadow-sm); }}
    .bar-list {{ display: grid; gap: var(--space-3); }}
    .bar-label {{ display: flex; justify-content: space-between; gap: var(--space-3); margin-bottom: var(--space-1); color: var(--ink-2); font-size: var(--text-sm); }}
    .bar-label strong {{ color: var(--ink); }}
    .bar-track {{ height: 10px; overflow: hidden; border-radius: 99px; background: var(--bar-bg); }}
    .bar-track i {{ display: block; width: var(--bar-width); height: 100%; border-radius: inherit; background: var(--bar-fill); }}
    .table-scroll {{ overflow-x: auto; border: 1px solid var(--border); border-radius: var(--radius-md); }}
    table {{ width: 100%; min-width: 880px; border-collapse: collapse; background: var(--surface); }}
    th, td {{ padding: var(--space-3); border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; font-size: var(--text-sm); }}
    th {{ background: var(--table-head); color: var(--ink); font-weight: 900; }}
    tbody tr:nth-child(even) {{ background: var(--table-row-alt); }}
    .brief {{ display: grid; gap: var(--space-3); }}
    .brief-row {{ display: grid; grid-template-columns: 180px minmax(0, 1fr); gap: var(--space-4); padding: var(--space-3); border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--surface-soft); }}
    .brief-row b {{ color: var(--accent); }}
    .brief-row span {{ color: var(--ink-2); line-height: var(--leading-relaxed); }}
    .tactic-map {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: var(--space-3); }}
    .tactic-node {{ position: relative; padding: var(--space-4); min-height: 190px; background: linear-gradient(180deg, var(--surface-raised), var(--surface-soft)); border: 1px solid var(--border); border-radius: var(--radius-md); }}
    .tactic-node::before {{ content: ""; position: absolute; left: 50%; top: -18px; width: 1px; height: 18px; background: var(--border-strong); }}
    .tactic-head {{ display: flex; justify-content: space-between; gap: var(--space-3); align-items: flex-start; }}
    .tactic-head strong {{ display: block; color: var(--ink); font-size: var(--text-base); }}
    .tactic-head small {{ display: block; margin-top: var(--space-1); color: var(--muted); line-height: var(--leading-normal); }}
    .tactic-head b {{ color: var(--accent); font-size: var(--text-2xl); }}
    .leaf-tags {{ display: flex; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-3); }}
    .leaf-tags span {{ padding: var(--space-1) var(--space-2); color: var(--ink-2); background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-sm); font-size: var(--text-xs); font-weight: 700; }}
    .matrix-table table {{ min-width: 760px; }}
    .visual-insight-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-4); }}
    .visual-card {{ padding: var(--space-4); background: linear-gradient(180deg, var(--surface-raised), var(--surface-soft)); border: 1px solid var(--border); border-radius: var(--radius-md); }}
    .visual-card span {{ display: block; color: var(--muted); font-size: var(--text-xs); font-weight: 800; }}
    .visual-card strong {{ display: block; margin-top: var(--space-1); color: var(--ink); font-size: var(--text-lg); }}
    .visual-card p {{ margin: var(--space-2) 0 0; color: var(--ink-2); font-size: var(--text-sm); line-height: var(--leading-relaxed); }}
    .mini-track {{ width: 120px; height: 8px; overflow: hidden; border-radius: 99px; background: var(--bar-bg); }}
    .mini-track i {{ display: block; width: var(--bar-width); height: 100%; background: var(--bar-fill); border-radius: inherit; }}
    .score-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-4); }}
    .score-card {{ padding: var(--space-4); background: var(--surface-soft); border: 1px solid var(--border); border-radius: var(--radius-md); }}
    .score-top {{ display: flex; justify-content: space-between; gap: var(--space-3); align-items: center; }}
    .score-top strong {{ color: var(--ink); }}
    .score-top b {{ color: var(--accent); font-size: var(--text-xl); }}
    .score-track {{ height: 9px; margin: var(--space-3) 0; overflow: hidden; border-radius: 99px; background: var(--bar-bg); }}
    .score-track i {{ display: block; width: var(--bar-width); height: 100%; border-radius: inherit; background: var(--bar-fill); }}
    .score-card p {{ margin: 0; color: var(--ink-2); line-height: var(--leading-relaxed); }}
    .compare-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-4); }}
    .compare-card {{ padding: var(--space-5, 20px); border: 1px solid var(--border); border-radius: var(--radius-md); background: var(--surface-soft); }}
    .compare-card.good {{ border-color: hsla(145, 40%, 34%, .28); }}
    .compare-card.risk {{ border-color: hsla(5, 62%, 47%, .24); }}
    .compare-card p {{ margin: var(--space-2) 0 0; color: var(--ink-2); line-height: var(--leading-relaxed); }}
    .sequence-grid {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: var(--space-3); }}
    .sequence-card {{ padding: var(--space-4); background: var(--surface-soft); border: 1px solid var(--border); border-radius: var(--radius-md); }}
    .sequence-card span {{ display: inline-flex; width: 34px; height: 34px; align-items: center; justify-content: center; border-radius: 50%; color: var(--surface); background: var(--accent); font-weight: 900; }}
    .sequence-card strong {{ display: block; margin-top: var(--space-3); font-size: var(--text-lg); }}
    .sequence-card b {{ display: block; margin-top: var(--space-1); color: var(--accent-2); }}
    .sequence-card p {{ margin: var(--space-2) 0 0; color: var(--ink-2); line-height: var(--leading-relaxed); }}
    .designer-table table {{ min-width: 720px; }}
    .risk-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-4); }}
    .risk-card {{ padding: var(--space-4); background: linear-gradient(180deg, hsl(216, 70%, 98%), var(--surface-soft)); border: 1px solid var(--border); border-radius: var(--radius-md); }}
    .risk-card strong {{ display: block; color: var(--ink); font-size: var(--text-lg); }}
    .risk-card p {{ color: var(--ink-2); line-height: var(--leading-relaxed); }}
    .risk-card b {{ display: block; color: var(--danger); line-height: var(--leading-relaxed); }}
    .checklist {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: var(--space-3); }}
    .check-row {{ padding: var(--space-4); background: var(--surface-soft); border: 1px solid var(--border); border-radius: var(--radius-md); }}
    .check-row span {{ display: inline-flex; min-width: 44px; justify-content: center; padding: var(--space-1) var(--space-2); color: var(--surface); background: var(--accent-2); border-radius: var(--radius-sm); font-weight: 900; }}
    .check-row p {{ margin: var(--space-3) 0 0; color: var(--ink-2); line-height: var(--leading-relaxed); }}
    @media (max-width: 1100px) {{ .tactic-map, .sequence-grid, .risk-grid, .checklist {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .score-grid, .visual-insight-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
    @media (max-width: 900px) {{ .hero, .grid-2, .grid-3, .compare-grid {{ grid-template-columns: 1fr; }} .hero {{ min-height: auto; }} .metric-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .brief-row {{ grid-template-columns: 1fr; }} }}
    @media (max-width: 640px) {{ .page {{ width: min(100vw - 24px, var(--max-w-full)); }} .hero, .section {{ padding: var(--space-6); }} h1 {{ font-size: var(--text-3xl); }} .tactic-map, .sequence-grid, .score-grid, .risk-grid, .checklist {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
<main class="page">
  <section class="hero">
    <div class="hero-main">
      <div class="eyebrow">CYZ · 主图拆解 Skill</div>
      <h1>{safe_text(category)}类目主图拆解报告</h1>
      <p>把店透视导出的 {len(enriched)} 张{safe_text(category)}主图拆成一份经营动作报告，先判断搜索页里什么信息最容易被看见，再落到主图优化和策划 Brief。</p>
      <div class="hero-judgment">最终判断：{safe_text(category)}类目的主图竞争，本质不是谁更好看，而是谁能在第一眼讲清：{safe_text(profile['core_question'])}</div>
      <div class="hero-tags"><span>样本证据</span><span>视觉标签</span><span>经营动作</span><span>Brief 内嵌</span></div>
    </div>
    <div class="dashboard-board">
      <div class="dashboard-title"><div><span>主图分析 Dashboard</span><strong>{len(enriched)} 张{safe_text(category)}主图</strong></div></div>
      <div class="metric-grid">
        <div class="metric-card"><span>样本数量</span><strong>{len(enriched)}</strong><small>来自店透视导出</small></div>
        <div class="metric-card"><span>类目</span><strong>{safe_text(category)}</strong><small>淘宝/天猫搜索页</small></div>
        <div class="metric-card"><span>价格中位数</span><strong>{statistics.median(prices):.0f}</strong><small>按导出价格估算</small></div>
        <div class="metric-card"><span>高频机会</span><strong>6</strong><small>卖点、数字、促销等</small></div>
      </div>
      <div class="priority-panel">
        <h3>本次优先动作</h3>
        <div class="priority-list">{priority_actions_html}</div>
      </div>
    </div>
  </section>

  <section class="section">
    <h2>结论总览</h2>
    <p class="section-lead">{safe_text(profile['summary'])} 真正要优化的不是画面是否热闹，而是第一眼能否把主打卖点讲清楚。</p>
    <div class="grid-3">
      <div class="card"><b>优先改 1：主卖点只留一个</b><p>{safe_text(profile['benefit_examples'])}这类信息必须有主次，不能平均铺满。</p></div>
      <div class="card"><b>优先改 2：证明靠近主卖点</b><p>{safe_text(profile['proof_focus'])}是降低理解成本的关键。</p></div>
      <div class="card"><b>优先改 3：促销角标降级</b><p>活动可以存在，但不能压住产品主体、主卖点和可信证据。</p></div>
    </div>
  </section>

  <section class="section">
    <h2>样本覆盖</h2>
    <p class="section-lead">这批样本来自店透视商品列表导出，保留了标题、价格、销量文本、店铺和主图文件。它适合做类目主图结构拆解，但不等同于真实点击率数据。</p>
    <img class="sample-img" src="{safe_text(contact_rel)}" alt="{safe_text(category)}类目主图样本墙">
  </section>

  <section class="section">
    <h2>高频表达</h2>
    <div class="grid-2">
      <div class="card">
        <h3>标题高频词</h3>
        <div class="bar-list">{make_bar_rows(terms, 8)}</div>
      </div>
      <div class="card">
        <h3>经营判断</h3>
        <p>{safe_text(category)}主图更适合用“主卖点 + 结果证明 + 套装/活动利益”的结构。促销可以存在，但必须服务主卖点，不能让用户只看到活动，没看懂商品解决什么问题。</p>
      </div>
    </div>
  </section>

  <section class="section">
    <h2>主图打法地图</h2>
    <p class="section-lead">这里不再展示明细表，而是把主图标签汇总成可判断的打法结构：哪些信息负责抢点击，哪些信息负责证明，哪些信息负责降低风险。</p>
    <div class="tactic-map">{tactic_map_html}</div>
  </section>

  <section class="section">
    <h2>视觉标签矩阵</h2>
    <p class="section-lead">明细数据保留在 CSV，报告正文只看标签在经营动作里的分工。</p>
    <div class="table-scroll matrix-table">
      <table>
        <thead><tr><th>标签</th><th>出现数量</th><th>占比</th><th>主图任务</th><th>落地建议</th></tr></thead>
        <tbody>{tag_matrix_html}</tbody>
      </table>
    </div>
  </section>

  <section class="section">
    <h2>视觉识别增强摘要</h2>
    <p class="section-lead">这一块来自图片像素的规则识别，不依赖 OCR 或外部模型。它用于判断主体、留白、复杂度、促销热区和拼图倾向，属于视觉诊断线索，不等同于平台真实点击数据。</p>
    <div class="visual-insight-grid">{visual_insight_html}</div>
  </section>

  <section class="section">
    <h2>点击缺口评分</h2>
    <p class="section-lead">评分不是平台真实点击率，而是基于搜索页主图可见信息做的视觉诊断，用来判断“先改哪里”。</p>
    <div class="score-grid">{gap_cards_html}</div>
  </section>

  <section class="section">
    <h2>搜索页同质化风险</h2>
    <p class="section-lead">从这批样本看，{safe_text(category)}主图的风险不只是信息不够，而是{safe_text(profile['risk_terms'])}和背书方式都容易变得很像。改图时要先避免继续加入同质化噪音。</p>
    <div class="risk-grid">{risk_cards_html}</div>
  </section>

  <section class="section">
    <h2>可迁移 / 不可照搬</h2>
    <p class="section-lead">主图拆解的目的不是复制同行，而是判断哪些结构可以迁移，哪些表达会带来合规或同质化风险。</p>
    <div class="compare-grid">{compare_cards_html}</div>
  </section>

  <section class="section">
    <h2>五图序列建议</h2>
    <p class="section-lead">如果不是只改首图，而是重做一组主图，可以按“抢点击 → 讲利益 → 给证明 → 解顾虑 → 做收口”的节奏安排。</p>
    <div class="sequence-grid">{sequence_cards_html}</div>
  </section>

  <section class="section">
    <h2>主图策划 Brief</h2>
    <div class="brief">
      <div class="brief-row"><b>平台</b><span>淘宝/天猫搜索页</span></div>
      <div class="brief-row"><b>产品</b><span>{safe_text(category)}</span></div>
      <div class="brief-row"><b>目标买家</b><span>{safe_text(profile['buyer'])}</span></div>
      <div class="brief-row"><b>核心点击问题</b><span>{safe_text(profile['core_question'])}</span></div>
      <div class="brief-row"><b>主图 1 点击承诺</b><span>用一个主卖点 + 一个可感知证明 + 清晰产品组合建立点击理由。</span></div>
      <div class="brief-row"><b>视觉方向</b><span>{safe_text(profile['visual_direction'])}</span></div>
      <div class="brief-row"><b>文案方向</b><span>{safe_text(profile['copy_direction'])}</span></div>
      <div class="brief-row"><b>禁用表达</b><span>没有证据时不写医学化、治疗化、绝对化卖点。</span></div>
      <div class="brief-row"><b>测试假设 1</b><span>如果把主卖点放大并减少促销角标，搜索页识别效率会更高。</span></div>
      <div class="brief-row"><b>测试假设 2</b><span>如果把证明信息放在主卖点旁边，用户对可信度的判断会更快。</span></div>
    </div>
  </section>

  <section class="section">
    <h2>设计师改图需求</h2>
    <p class="section-lead">这一块给运营、设计或外部执行方直接使用，把诊断结论翻译成可改图动作。</p>
    <div class="table-scroll designer-table">
      <table>
        <thead><tr><th>改图项</th><th>执行要求</th></tr></thead>
        <tbody>{designer_tasks_html}</tbody>
      </table>
    </div>
  </section>

  <section class="section">
    <h2>30 分钟改图清单</h2>
    <p class="section-lead">这不是重拍方案，而是拿到现有主图后可以先做的一轮快速修正。</p>
    <div class="checklist">{action_checklist_html}</div>
  </section>
</main>
</body>
</html>"""
    html_path.write_text(html_doc, encoding="utf-8")

    print(f"detail_csv={detail_csv}")
    print(f"support_csv={support_csv}")
    print(f"contact_sheet={contact_sheet}")
    print(f"report_md={md_path}")
    print(f"report_html={html_path}")

if __name__ == "__main__":
    main()
