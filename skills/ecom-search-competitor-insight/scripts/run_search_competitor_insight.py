#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Generate search-result competitor insight reports from 店透视 style exports.

The script intentionally avoids third-party dependencies so it can run in a
fresh Codex workspace. XLSX files are read through the OpenXML zip structure.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
import re
import statistics
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable

NS = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
FORMAL_DIR = "搜索结果页竞品洞察Skill-正式输出"

FIELD_ALIASES = {
    "image_url": ["主图", "主图链接", "主图URL", "image_url", "图片"],
    "title": ["标题", "商品标题", "商品名称", "title"],
    "item_id": ["商品ID", "商品id", "item_id", "ID"],
    "category": ["类目", "类目路径", "category"],
    "price": ["价格", "现价", "price"],
    "sales_text": ["销量", "付款人数", "收货人数", "sales"],
    "tags": ["标签", "SKU标签", "商品标签"],
    "activity": ["活动信息", "活动标识", "优惠信息", "促销"],
    "shop": ["所属店铺", "店铺名称", "shop"],
    "is_tmall": ["是否天猫", "天猫", "tmall"],
    "seller": ["卖家旺旺", "掌柜", "seller"],
    "location": ["所在地", "发货地", "location"],
    "item_url": ["商品链接", "链接", "url"],
}

DEFAULT_TERMS = [
    "自动", "全自动", "速开", "免搭建", "折叠", "便携", "轻量化", "充气", "黑胶", "防晒",
    "防雨", "防暴雨", "防水", "加厚", "双层", "过夜", "露营", "户外", "野营", "野餐",
    "公园", "沙滩", "旅行", "家庭", "大号", "屋脊", "天幕", "车尾", "民宿", "酒店",
    "帆船", "帐篷", "装备", "四季", "3人", "4人", "5人", "6人", "多人", "亲子",
    "收纳", "大空间", "遮阳", "防风", "涂银", "牛津布", "碳纤维", "铝杆", "超轻",
]

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
LEXICON_DIR = SKILL_ROOT / "references" / "category_lexicons"

@dataclass
class Product:
    source_file: str
    row_index: int
    image_url: str = ""
    title: str = ""
    item_id: str = ""
    category: str = ""
    price: float | None = None
    price_text: str = ""
    sales_value: float | None = None
    sales_text: str = ""
    tags: str = ""
    activity: str = ""
    shop: str = ""
    is_tmall: str = ""
    seller: str = ""
    location: str = ""
    item_url: str = ""
    dedupe_key: str = ""

def read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(errors="ignore")

def load_lexicon(category: str | None = None, lexicon_file: str | None = None) -> dict:
    if lexicon_file:
        path = Path(lexicon_file)
    else:
        name = category or "generic"
        path = LEXICON_DIR / f"{name}.json"
        if not path.exists():
            path = LEXICON_DIR / "generic.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        data = {"name": "fallback", "description": "fallback built-in terms", "term_groups": {"通用": DEFAULT_TERMS}}
    groups = data.get("term_groups") or {}
    terms = []
    for group_terms in groups.values():
        terms.extend(str(term) for term in group_terms)
    data["_path"] = str(path)
    data["_terms"] = sorted(set(term for term in terms if term))
    return data

def col_to_idx(cell_ref: str) -> int:
    letters = "".join(ch for ch in cell_ref if ch.isalpha())
    value = 0
    for ch in letters:
        value = value * 26 + ord(ch.upper()) - 64
    return value

def cell_text(cell: ET.Element, shared: list[str]) -> str:
    cell_type = cell.attrib.get("t")
    if cell_type == "s":
        node = cell.find("a:v", NS)
        if node is not None and node.text is not None:
            return shared[int(node.text)]
        return ""
    if cell_type == "inlineStr":
        return "".join(t.text or "" for t in cell.findall(".//a:t", NS))
    node = cell.find("a:v", NS)
    return node.text if node is not None and node.text is not None else ""

def parse_xlsx(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("a:si", NS):
                shared.append("".join(t.text or "" for t in item.findall(".//a:t", NS)))

        sheet_names = sorted(
            p for p in archive.namelist()
            if p.startswith("xl/worksheets/sheet") and p.endswith(".xml")
        )
        if not sheet_names:
            return rows

        root = ET.fromstring(archive.read(sheet_names[0]))
        header: list[str] | None = None
        for row in root.findall("a:sheetData/a:row", NS):
            values_by_col: dict[int, str] = {}
            for cell in row.findall("a:c", NS):
                values_by_col[col_to_idx(cell.attrib.get("r", ""))] = cell_text(cell, shared)
            if not values_by_col:
                continue
            values = [values_by_col.get(i, "") for i in range(1, max(values_by_col) + 1)]
            row_no = int(row.attrib.get("r", "0"))
            if row_no == 1:
                header = [v.strip() for v in values]
                continue
            if header and any(v.strip() for v in values if isinstance(v, str)):
                record = {header[i]: values[i].strip() if i < len(values) and values[i] else "" for i in range(len(header))}
                rows.append(record)
    return rows

def parse_csv(path: Path) -> list[dict[str, str]]:
    text = read_text(path)
    sample = text.splitlines()[:5]
    dialect = csv.Sniffer().sniff("\n".join(sample)) if sample else csv.excel
    return list(csv.DictReader(text.splitlines(), dialect=dialect))

def get_field(row: dict[str, str], logical: str) -> str:
    for name in FIELD_ALIASES[logical]:
        if name in row and row[name] is not None:
            return str(row[name]).strip()
    return ""

def parse_price(text: str) -> float | None:
    if not text:
        return None
    match = re.search(r"\d+(?:\.\d+)?", str(text).replace(",", ""))
    return float(match.group(0)) if match else None

def parse_sales(text: str) -> float | None:
    if not text:
        return None
    cleaned = str(text).replace(",", "").replace("+", "")
    match = re.search(r"(\d+(?:\.\d+)?)(万)?", cleaned)
    if not match:
        return None
    value = float(match.group(1))
    if match.group(2) == "万":
        value *= 10000
    return value

def normalize_url(url: str) -> str:
    if not url:
        return ""
    return re.sub(r"[?&]spm=[^&]+", "", url.strip())

def dedupe_key(product: Product) -> str:
    if product.item_id:
        return "id:" + product.item_id
    if product.item_url:
        return "url:" + normalize_url(product.item_url)
    return "fallback:" + "|".join([product.title, product.shop, product.price_text])

def load_products(paths: Iterable[Path]) -> tuple[list[Product], dict]:
    raw_products: list[Product] = []
    file_stats = []
    for path in paths:
        if path.suffix.lower() == ".xlsx":
            rows = parse_xlsx(path)
        elif path.suffix.lower() == ".csv":
            rows = parse_csv(path)
        else:
            continue
        file_stats.append({"file": path.name, "rows": len(rows)})
        for idx, row in enumerate(rows, 2):
            product = Product(
                source_file=path.name,
                row_index=idx,
                image_url=get_field(row, "image_url"),
                title=get_field(row, "title"),
                item_id=get_field(row, "item_id"),
                category=get_field(row, "category"),
                price=parse_price(get_field(row, "price")),
                price_text=get_field(row, "price"),
                sales_value=parse_sales(get_field(row, "sales_text")),
                sales_text=get_field(row, "sales_text"),
                tags=get_field(row, "tags"),
                activity=" ".join(x for x in [get_field(row, "activity")] if x),
                shop=get_field(row, "shop"),
                is_tmall=get_field(row, "is_tmall"),
                seller=get_field(row, "seller"),
                location=get_field(row, "location"),
                item_url=get_field(row, "item_url"),
            )
            product.dedupe_key = dedupe_key(product)
            raw_products.append(product)

    unique: dict[str, Product] = {}
    for product in raw_products:
        if product.dedupe_key not in unique:
            unique[product.dedupe_key] = product

    stats = {
        "file_count": len(file_stats),
        "file_stats": file_stats,
        "raw_rows": len(raw_products),
        "unique_products": len(unique),
        "duplicate_rows": len(raw_products) - len(unique),
    }
    return list(unique.values()), stats

def safe_median(values: list[float]) -> float | None:
    return statistics.median(values) if values else None

def pct(part: float, total: float) -> str:
    if not total:
        return "0%"
    return f"{part / total * 100:.1f}%"

def money(value: float | None) -> str:
    if value is None:
        return "缺失"
    if value >= 100:
        return f"{value:.0f}"
    return f"{value:.2f}".rstrip("0").rstrip(".")

def num(value: float | None) -> str:
    if value is None:
        return "缺失"
    if value >= 10000:
        return f"{value / 10000:.1f}万"
    return f"{value:.0f}"

def percent_number(value: str | float | int | None) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("%", "")
    try:
        return float(text)
    except ValueError:
        return 0.0

def clamp_pct(value: float, low: float = 4.0, high: float = 100.0) -> float:
    return max(low, min(high, value))

def quantile(values: list[float], q: float) -> float:
    if not values:
        return 0
    ordered = sorted(values)
    index = (len(ordered) - 1) * q
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return ordered[int(index)]
    return ordered[lower] * (upper - index) + ordered[upper] * (index - lower)

def price_bands(products: list[Product]) -> list[dict]:
    priced = [p for p in products if p.price is not None]
    prices = [p.price for p in priced if p.price is not None]
    if not prices:
        return []
    q1, q2, q3 = quantile(prices, 0.25), quantile(prices, 0.5), quantile(prices, 0.75)
    definitions = [
        ("低价带", -float("inf"), q1),
        ("中低价带", q1, q2),
        ("中高价带", q2, q3),
        ("高价带", q3, float("inf")),
    ]
    rows = []
    for name, low, high in definitions:
        group = [
            p for p in priced
            if p.price is not None and (p.price <= high if low == -float("inf") else low < p.price <= high)
        ]
        sales = [p.sales_value for p in group if p.sales_value is not None]
        rows.append({
            "band": name,
            "range": f"{money(low if low != -float('inf') else min(prices))}-{money(high if high != float('inf') else max(prices))}",
            "count": len(group),
            "share": pct(len(group), len(priced)),
            "sales_sum": sum(sales) if sales else None,
            "avg_sales": sum(sales) / len(sales) if sales else None,
            "sample_title": group[0].title if group else "",
        })
    return rows

def extract_terms(product: Product, lexicon: dict | None = None) -> set[str]:
    text = f"{product.title} {product.tags} {product.activity}"
    found = set()
    terms = (lexicon or {}).get("_terms") or DEFAULT_TERMS
    for term in terms:
        if term and term in text:
            found.add(term)
    for people in re.findall(r"\d+\s*人", text):
        found.add(people.replace(" ", ""))
    return found

def term_matrix(products: list[Product], lexicon: dict | None = None) -> list[dict]:
    total = len(products)
    rows = []
    for term in sorted(set().union(*(extract_terms(p, lexicon) for p in products)) if products else []):
        matched = [p for p in products if term in extract_terms(p, lexicon)]
        sales = [p.sales_value for p in matched if p.sales_value is not None]
        prices = [p.price for p in matched if p.price is not None]
        rows.append({
            "term": term,
            "count": len(matched),
            "coverage": pct(len(matched), total),
            "sales_sum": sum(sales) if sales else None,
            "avg_sales": sum(sales) / len(sales) if sales else None,
            "avg_price": sum(prices) / len(prices) if prices else None,
            "sample_title": matched[0].title if matched else "",
        })
    rows.sort(key=lambda r: (r["count"], r["avg_sales"] or 0), reverse=True)
    return rows

def counter_rows(products: list[Product], attr: str, top_n: int = 10) -> list[dict]:
    groups: dict[str, list[Product]] = defaultdict(list)
    for product in products:
        value = getattr(product, attr) or "缺失"
        groups[value].append(product)
    rows = []
    for value, group in groups.items():
        sales = [p.sales_value for p in group if p.sales_value is not None]
        rows.append({
            "name": value,
            "count": len(group),
            "share": pct(len(group), len(products)),
            "sales_sum": sum(sales) if sales else None,
        })
    rows.sort(key=lambda r: (r["count"], r["sales_sum"] or 0), reverse=True)
    return rows[:top_n]

def is_tmall_product(product: Product) -> bool:
    value = (product.is_tmall or "").strip().lower()
    return value in {"是", "天猫", "tmall", "true", "1", "yes", "y"}

def avg(values: list[float | int | None]) -> float | None:
    clean = [float(v) for v in values if v is not None]
    return sum(clean) / len(clean) if clean else None

def location_compare(products: list[Product]) -> dict:
    groups: dict[str, list[Product]] = defaultdict(list)
    for product in products:
        if product.location and product.location != "缺失":
            region = product.location.split()[0] if product.location.split() else product.location
            groups[region].append(product)
    if len(groups) < 2:
        return {}
    top_name, top_group = max(groups.items(), key=lambda item: len(item[1]))
    other_group = [p for name, group in groups.items() if name != top_name for p in group]
    if not other_group:
        return {}

    def profile(group: list[Product]) -> dict:
        sales = [p.sales_value for p in group if p.sales_value is not None]
        prices = [p.price for p in group if p.price is not None]
        return {
            "count": len(group),
            "avg_price": avg(prices),
            "median_price": safe_median(prices),
            "avg_sales": avg(sales),
            "sales_sum": sum(sales) if sales else None,
            "tmall_share": pct(sum(1 for p in group if is_tmall_product(p)), len(group)),
        }

    top = profile(top_group)
    other = profile(other_group)
    count_ratio = top["count"] / other["count"] if other["count"] else None
    top_label = f"{top_name}产业带" if count_ratio and count_ratio >= 1.5 else f"{top_name}区域"
    top_price = top["avg_price"]
    other_price = other["avg_price"]
    top_sales = top["avg_sales"]
    other_sales = other["avg_sales"]
    direction = []
    if count_ratio:
        if count_ratio >= 1:
            direction.append(f"{top_label} 商品数约为其他地区的 {count_ratio:.1f} 倍")
        else:
            direction.append(f"{top_label} 是单一地区里商品数最多的一组，但其他地区合计仍更多")
    if top_price is not None and other_price is not None:
        direction.append("均价更低" if top_price < other_price else "均价更高")
    if top_sales is not None and other_sales is not None:
        direction.append("单品均销量更高" if top_sales > other_sales else "单品均销量更低")

    if count_ratio and count_ratio < 1.5:
        meaning = f"{top_label} 有局部供给优势，但当前样本不是绝对产业带碾压格局，竞争仍然比较分散。"
        action = "新链接不要只盯一个产地，要同时拆头部店铺、价格带和高频词，找出更容易迁移的搜索页答案。"
    elif top_price is not None and other_price is not None and top_price < other_price:
        meaning = f"{top_label} 更像供应链/产业带型打法：供给密度高、价格更压缩，优势来自规模、周转和上新效率。"
        action = "非主产区玩家不要直接拼低价，应该把差异化产品、品牌信任、服务承诺或场景化主图放到第一屏。"
    else:
        meaning = f"{top_label} 不只是数量集中，还可能承担更高客单或更强品牌/服务表达。"
        action = "新链接要先拆它为什么能卖这个价，再决定跟价格、跟场景，还是绕到细分人群。"

    return {
        "top_name": top_label,
        "top": top,
        "other_name": "其他地区",
        "other": other,
        "summary": "；".join(direction) + "。",
        "meaning": meaning,
        "action": action,
    }

def layer_compare_summary(layers: list[dict]) -> dict:
    if len(layers) < 2:
        return {}
    by_name = {row.get("layer"): row for row in layers}
    head = by_name.get("头部") or layers[0]
    waist = by_name.get("腰部") or (layers[1] if len(layers) > 1 else {})
    tail = by_name.get("尾部") or (layers[-1] if len(layers) > 2 else {})
    head_price = head.get("price_median")
    tail_price = tail.get("price_median")
    waist_price = waist.get("price_median")
    if head_price is not None and tail_price is not None and head_price < tail_price:
        meaning = "头部并不是靠高价取胜，而是靠性价比、搜索页第一眼表达和销量积累形成正循环。"
        action = "新链接如果低价切入，要直面头部已有的流量壁垒；如果不拼低价，就必须用内容/品牌/场景把差异讲透。"
    elif head_price is not None and tail_price is not None and head_price > tail_price:
        meaning = "头部可以承接更高价格，说明买家愿意为信任、规格、品牌或服务边界付费。"
        action = "不要只做低价款，优先拆头部的信任证明、规格表达和主图承诺，再设计主推款。"
    else:
        meaning = "头腰尾的价格差异不明显，竞争重点更可能在标题词根、主图承诺、活动组合和店铺信任。"
        action = "先拆头部商品的搜索页表达，再从腰部寻找可迁移但竞争没那么重的切口。"
    return {
        "summary": f"头部 {head.get('count', 0)} 个商品贡献 {head.get('sales_share', '缺失')} 的样本销量；腰部价格中位数 {money(waist_price)}，尾部价格中位数 {money(tail_price)}。",
        "meaning": meaning,
        "action": action,
    }

def hhi_from_counts(counts: list[int]) -> float:
    total = sum(counts)
    if not total:
        return 0
    return sum((c / total * 100) ** 2 for c in counts)

def classify_market_structure(hhi: float, shop_count: int, total: int) -> str:
    if total == 0:
        return "样本不足"
    if hhi < 500 and shop_count >= total * 0.45:
        return "分散竞争，白牌/多店混战明显"
    if hhi < 1500:
        return "相对分散，头部有优势但没有绝对垄断"
    if hhi < 2500:
        return "适度集中，需要重点研究头部店铺打法"
    return "高度集中，新链接需要避开头部正面硬碰"

def classify_product_type(product: Product, lexicon: dict | None = None) -> str:
    text = f"{product.title} {product.tags}"
    if lexicon:
        best_label = ""
        best_count = 0
        for label, terms in (lexicon.get("term_groups") or {}).items():
            count = sum(1 for term in terms if term and str(term) in text)
            if count > best_count:
                best_label = str(label)
                best_count = count
        if best_count > 0:
            return best_label
    rules = [
        ("场景/人群", ["家庭", "户外", "办公室", "宿舍", "儿童", "成人", "老人", "新手", "专业"]),
        ("规格/容量", ["小号", "中号", "大号", "加大", "超大", "便携", "轻量", "加厚", "多功能", "可折叠"]),
        ("功能/性能", ["防水", "防晒", "防潮", "耐用", "易清洗", "免安装", "速干", "高效", "稳定"]),
        ("信任/服务", ["包邮", "退货宝", "质保", "售后", "品牌", "认证", "销量", "回购"]),
        ("促销/利益", ["券", "满减", "直降", "赠", "买", "限时", "淘金币", "超级立减"]),
    ]
    for label, words in rules:
        if any(word in text for word in words):
            return label
    return "其他商品"

def product_type_rows(products: list[Product], lexicon: dict | None = None) -> list[dict]:
    groups: dict[str, list[Product]] = defaultdict(list)
    for product in products:
        groups[classify_product_type(product, lexicon)].append(product)
    rows = []
    for label, group in groups.items():
        sales = [p.sales_value for p in group if p.sales_value is not None]
        prices = [p.price for p in group if p.price is not None]
        rows.append({
            "type": label,
            "count": len(group),
            "share": pct(len(group), len(products)),
            "sales_sum": sum(sales) if sales else None,
            "avg_sales": sum(sales) / len(sales) if sales else None,
            "median_price": safe_median(prices),
            "sample_title": sorted(group, key=lambda p: p.sales_value or 0, reverse=True)[0].title if group else "",
        })
    rows.sort(key=lambda r: (r["sales_sum"] or 0, r["count"]), reverse=True)
    return rows

def sales_layers(products: list[Product]) -> list[dict]:
    ranked = sorted([p for p in products if p.sales_value is not None], key=lambda p: p.sales_value or 0, reverse=True)
    if not ranked:
        return []
    n = len(ranked)
    boundaries = [
        ("头部", 0, max(1, math.ceil(n * 0.10)), "样本里最值得拆主图、标题和SKU的商品"),
        ("腰部", max(1, math.ceil(n * 0.10)), max(2, math.ceil(n * 0.40)), "判断常规商家还能靠什么出单"),
        ("尾部", max(2, math.ceil(n * 0.40)), n, "识别低效表达和不要照搬的打法"),
    ]
    rows = []
    for name, start, end, note in boundaries:
        group = ranked[start:end]
        if not group:
            continue
        prices = [p.price for p in group if p.price is not None]
        sales = [p.sales_value for p in group if p.sales_value is not None]
        rows.append({
            "layer": name,
            "count": len(group),
            "sales_sum": sum(sales),
            "sales_share": pct(sum(sales), sum(p.sales_value or 0 for p in ranked)),
            "sales_median": safe_median(sales),
            "price_median": safe_median(prices),
            "top_title": group[0].title,
            "note": note,
        })
    return rows

ACTIVITY_TERMS = ["超级立减", "包邮", "淘金币", "退货宝", "券", "新会员", "满减", "买", "赠", "优惠", "限时"]

def activity_matrix(products: list[Product]) -> list[dict]:
    rows = []
    for term in ACTIVITY_TERMS:
        group = [p for p in products if term in (p.activity or "")]
        if not group:
            continue
        sales = [p.sales_value for p in group if p.sales_value is not None]
        rows.append({
            "term": term,
            "count": len(group),
            "coverage": pct(len(group), len(products)),
            "sales_sum": sum(sales) if sales else None,
            "sample_activity": next((p.activity for p in group if p.activity), ""),
        })
    rows.sort(key=lambda r: (r["count"], r["sales_sum"] or 0), reverse=True)
    return rows

def top_products(products: list[Product], n: int = 10, lexicon: dict | None = None) -> list[dict]:
    rows = []
    for idx, product in enumerate(sorted(products, key=lambda p: p.sales_value or 0, reverse=True)[:n], 1):
        rows.append({
            "rank": idx,
            "title": product.title,
            "price": product.price,
            "sales_text": product.sales_text,
            "sales_value": product.sales_value,
            "shop": product.shop,
            "location": product.location,
            "type": classify_product_type(product, lexicon),
            "tags": product.tags,
            "activity": product.activity,
            "image_url": product.image_url,
            "item_url": product.item_url,
        })
    return rows

def build_opportunities(analysis: dict) -> tuple[list[dict], list[dict]]:
    metrics = analysis["metrics"]
    top_type = analysis["product_types"][0] if analysis["product_types"] else None
    top_band = max(analysis["price_bands"], key=lambda r: r["avg_sales"] or 0) if analysis["price_bands"] else None
    high_terms = analysis["high_potential_terms"]
    activities = analysis["activities"]
    opportunities = [
        {
            "name": "先选搜索页角色，不要只堆热门词",
            "evidence": f"高频词 TOP5 是 {'、'.join(r['term'] for r in analysis['common_terms'][:5])}，覆盖率已经很高。",
            "action": "标题保留准入词，主图第一屏只押一个主答案：速开、过夜防雨、家庭大空间、黑胶防晒或轻量便携。",
        },
        {
            "name": "用价格带决定 SKU 角色",
            "evidence": f"当前样本价格中位数 {money(metrics['price_median'])} 元；样本销售效率较高的价格段是 {top_band['band'] if top_band else '待补价格数据'}。",
            "action": "拆出引流款、主推款、形象款，不要让所有 SKU 都承担同一个卖点。",
        },
        {
            "name": "从头部类型里找可迁移打法",
            "evidence": f"样本内销量贡献较高的产品类型是 {top_type['type'] if top_type else '待补样本'}。",
            "action": "拆头部商品的标题结构、主图承诺和活动信息，但不要复制品牌词、资质和不可验证承诺。",
        },
    ]
    if high_terms:
        opportunities.append({
            "name": "测试低频高效表达",
            "evidence": "、".join(r["term"] for r in high_terms[:4]),
            "action": "把这些词放进副标题、主图角标或详情页解释位，先做小流量测试。",
        })
    risks = [
        {
            "name": "样本重复会放大局部判断",
            "evidence": f"原始 {analysis['stats']['raw_rows']} 行，去重后 {analysis['stats']['unique_products']} 个商品。",
            "control": "所有份额和排行按去重样本看，后续翻页导出也要先去重。",
        },
        {
            "name": "低价带高销量不等于适合跟价",
            "evidence": f"最低价 {money(metrics['price_min'])} 元，最高价 {money(metrics['price_max'])} 元，价差很大。",
            "control": "没有成本、投放和退货数据时，不输出强入场或利润判断。",
        },
        {
            "name": "活动信息容易压住产品理由",
            "evidence": f"活动信息覆盖 {metrics['activity_count']} 个商品。",
            "control": "促销可以保留，但主图第一眼仍要先讲清产品类型和使用场景。",
        },
    ]
    if activities:
        risks.append({
            "name": "促销话术同质化",
            "evidence": f"常见活动词包括 {'、'.join(r['term'] for r in activities[:4])}。",
            "control": "不要只模仿券、包邮、赠品，优先证明产品为什么值这个价。",
        })
    return opportunities, risks

def analysis_cards(analysis: dict) -> list[dict]:
    metrics = analysis["metrics"]
    product_types = analysis["product_types"]
    layers = analysis["sales_layers"]
    price_bands_data = analysis["price_bands"]
    terms = analysis["terms"]
    activities = analysis["activities"]
    top_share_type = max(product_types, key=lambda r: r.get("count") or 0) if product_types else {}
    top_sales_type = max(product_types, key=lambda r: r.get("sales_sum") or 0) if product_types else {}
    head = next((r for r in layers if r.get("layer") == "头部"), {})
    best_band = max(price_bands_data, key=lambda r: r.get("avg_sales") or 0) if price_bands_data else {}
    return [
        {
            "module": "市场结构",
            "finding": f"占比最高的是 {top_share_type.get('type', '待判断')}，样本销量贡献更靠前的是 {top_sales_type.get('type', '待判断')}。",
            "meaning": "供给主流和销量主流不一定是同一个答案，不能只按商品数量最多的类型去做主图。",
            "action": "先决定你要切主流供给、销量答案，还是做差异化侧翼，再定标题词根和主图第一屏。",
        },
        {
            "module": "销量分层",
            "finding": f"头部 {head.get('count', 0)} 个商品贡献 {head.get('sales_share', '缺失')} 的样本销量。",
            "meaning": "头部虹吸明显，腰尾部照抄头部表达很容易变成弱化版。",
            "action": "拆头部商品的搜索页答案，再从腰部找可迁移但竞争没那么重的表达。",
        },
        {
            "module": "价格带",
            "finding": f"样本内平均销量最高的是 {best_band.get('band', '待判断')}，价格区间 {best_band.get('range', '缺失')} 元。",
            "meaning": "这只能说明搜索页当前销量集中，不代表利润或投放效率。",
            "action": "用散点图找价格甜区和异常值，再拆引流款、主推款、形象款。",
        },
        {
            "module": "店铺格局",
            "finding": f"店铺 HHI 约 {metrics.get('shop_hhi', 0):.0f}，样本内店铺数 {metrics.get('shop_count', 0)} 个。",
            "meaning": "市场偏分散，但分散也意味着卖点表达容易同质化。",
            "action": "不要只看第一名，重点对比 TOP 店铺和腰部店铺的标题、主图和活动信息差异。",
        },
        {
            "module": "词根打法",
            "finding": f"高频词 TOP5 是 {'、'.join(r['term'] for r in terms[:5]) if terms else '缺失'}。",
            "meaning": "这些是准入词，不是差异化。继续堆词只会让搜索卡片更像同行。",
            "action": "把词根翻译成买家问题：搭建方式、天气能力、容量人数、使用场景、价格利益。",
        },
        {
            "module": "活动标签",
            "finding": f"常见活动标签是 {'、'.join(r['term'] for r in activities[:4]) if activities else '缺失'}。",
            "meaning": "促销信息密度高时，买家更难看清产品本身差异。",
            "action": "促销保留在辅助层，主图主体和标题前半段先讲产品选择理由。",
        },
    ]

def build_analysis(products: list[Product], stats: dict, keyword: str, lexicon: dict | None = None) -> dict:
    prices = [p.price for p in products if p.price is not None]
    sales = [p.sales_value for p in products if p.sales_value is not None]
    shops = Counter((p.shop or "缺失") for p in products)
    image_count = sum(1 for p in products if p.image_url)
    activity_count = sum(1 for p in products if p.activity and p.activity != "官方暂无数据")
    tmall_count = sum(1 for p in products if p.is_tmall == "是")
    terms = term_matrix(products, lexicon)
    bands = price_bands(products)
    top_items = top_products(products, 10, lexicon)
    top_band = max(bands, key=lambda r: r["avg_sales"] or 0) if bands else None
    hhi = hhi_from_counts(list(shops.values()))
    high_potential_terms = [
        r for r in terms
        if r["count"] <= max(3, len(products) * 0.2) and (r["avg_sales"] or 0) >= (sum(sales) / len(sales) * 1.2 if sales else 0)
    ][:6]
    common_terms = terms[:8]
    actions = build_actions(keyword, common_terms, high_potential_terms, top_band, activity_count, len(products))
    analysis = {
        "keyword": keyword,
        "stats": stats,
        "metrics": {
            "unique_products": len(products),
            "price_count": len(prices),
            "price_min": min(prices) if prices else None,
            "price_max": max(prices) if prices else None,
            "price_median": safe_median(prices),
            "sales_count": len(sales),
            "sales_sum": sum(sales) if sales else None,
            "sales_median": safe_median(sales),
            "sales_max": max(sales) if sales else None,
            "shop_count": len([s for s in shops if s != "缺失"]),
            "shop_hhi": hhi,
            "image_count": image_count,
            "activity_count": activity_count,
            "tmall_count": tmall_count,
            "market_structure": classify_market_structure(hhi, len([s for s in shops if s != "缺失"]), len(products)),
        },
        "price_bands": bands,
        "terms": terms,
        "product_types": product_type_rows(products, lexicon),
        "sales_layers": sales_layers(products),
        "activities": activity_matrix(products),
        "top_shops": counter_rows(products, "shop"),
        "top_locations": counter_rows(products, "location"),
        "location_compare": location_compare(products),
        "layer_compare": layer_compare_summary(sales_layers(products)),
        "top_items": top_items,
        "products": [product_public(p) for p in products],
        "common_terms": common_terms,
        "high_potential_terms": high_potential_terms,
        "actions": actions,
        "boundaries": build_boundaries(products, stats),
        "lexicon": {
            "name": (lexicon or {}).get("name", "fallback"),
            "description": (lexicon or {}).get("description", ""),
            "path": (lexicon or {}).get("_path", ""),
        },
    }
    opportunities, risks = build_opportunities(analysis)
    analysis["opportunities"] = opportunities
    analysis["risks"] = risks
    analysis["analysis_cards"] = analysis_cards(analysis)
    return analysis

def build_actions(keyword: str, common_terms: list[dict], high_terms: list[dict], top_band: dict | None, activity_count: int, total: int) -> list[dict]:
    common = "、".join(r["term"] for r in common_terms[:5]) or keyword
    high = "、".join(r["term"] for r in high_terms[:4]) or "容量人数、天气能力、使用场景"
    band = f"{top_band['band']}（{top_band['range']}元）" if top_band else "有价格数据后再判断"
    promo_note = "活动信息密度较高，主图和标题需要避免被促销压住核心产品理由" if total and activity_count / total >= 0.35 else "促销信息不是当前样本的唯一主线，先把产品类型和核心场景讲清楚"
    return [
        {
            "line": "标题",
            "diagnosis": f"`{common}` 是当前搜索页的高频表达，属于准入词，不适合只靠堆叠取胜。",
            "action": f"第一轮标题保留核心类目词，同时用 `{high}` 这类差异化词做组合测试。",
        },
        {
            "line": "主图",
            "diagnosis": "搜索页主图要先回答买家第一眼问题：这是什么、适合什么场景、为什么点它。",
            "action": "首图不要只堆装备感，优先明确搭建方式、容量/人数、天气能力和使用场景中的一个主答案。",
        },
        {
            "line": "价格/SKU",
            "diagnosis": f"样本内销售效率更值得先看的价格段是 {band}，但这只是当前导出样本的对比。",
            "action": "不要直接跟最低价，先拆引流款、主推款和形象款，给每个 SKU 一个明确的搜索页角色。",
        },
        {
            "line": "活动/详情页",
            "diagnosis": promo_note,
            "action": "详情页承接主图承诺，补清材质、防晒/防雨、收纳尺寸、适用人数、搭建步骤和售后边界。",
        },
    ]

def build_boundaries(products: list[Product], stats: dict) -> list[str]:
    boundaries = []
    if stats.get("duplicate_rows", 0) > 0:
        boundaries.append(f"多文件存在重复商品，已按商品ID/链接去重；原始 {stats['raw_rows']} 行，去重后 {stats['unique_products']} 个商品。")
    if not all(p.sales_text for p in products):
        boundaries.append("部分商品缺少销量文本，销售效率只按有值样本比较。")
    if not all(p.category and p.category != "官方暂无数据" for p in products):
        boundaries.append("类目字段存在官方暂无数据，子类目判断主要来自标题和标签。")
    boundaries.append("店透视导出是搜索结果页快照，只能支持样本内经营判断，不代表平台全量市场。")
    return boundaries

def product_public(product: Product) -> dict:
    return {
        "item_id": product.item_id,
        "title": product.title,
        "price": product.price,
        "sales_text": product.sales_text,
        "sales_value": product.sales_value,
        "tags": product.tags,
        "activity": product.activity,
        "shop": product.shop,
        "is_tmall": product.is_tmall,
        "location": product.location,
        "image_url": product.image_url,
        "item_url": product.item_url,
        "source_file": product.source_file,
    }

def write_csv(path: Path, rows: list[dict], headers: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(v).replace("\n", " ") for v in row) + " |")
    return "\n".join(lines)

def build_markdown(analysis: dict) -> str:
    m = analysis["metrics"]
    s = analysis["stats"]
    top = analysis["top_items"][0] if analysis["top_items"] else {}
    layer_compare = analysis.get("layer_compare") or {}
    location_compare_data = analysis.get("location_compare") or {}
    layer_compare_line = (
        f"对比小结：{layer_compare.get('summary', '')} {layer_compare.get('meaning', '')} 动作建议：{layer_compare.get('action', '')}"
        if layer_compare else "对比小结：当前样本不足，暂不输出头腰尾对比判断。"
    )
    location_compare_line = (
        f"产区/区域对比小结：{location_compare_data.get('summary', '')} {location_compare_data.get('meaning', '')} 动作建议：{location_compare_data.get('action', '')}"
        if location_compare_data else "产区/区域对比小结：当前样本所在地不足，暂不输出区域对比判断。"
    )
    lines = [
        f"# {analysis['keyword']} 搜索结果页竞品洞察报告",
        "",
        "> 本报告基于用户提供的搜索结果页商品列表导出生成。结论只代表当前样本，用于经营诊断和第一轮测试，不代表平台全量市场。",
        "",
        "## 01 关键数据速览",
        "",
        f"- 原始导出：{s['file_count']} 个文件，{s['raw_rows']} 行。",
        f"- 去重样本：{s['unique_products']} 个商品，重复行 {s['duplicate_rows']} 行。",
        f"- 价格范围：{money(m['price_min'])}-{money(m['price_max'])} 元，中位数 {money(m['price_median'])} 元。",
        f"- 店铺数量：{m['shop_count']} 个；当前样本天猫商品 {m['tmall_count']} 个。",
        f"- 主图链接覆盖：{m['image_count']} 个商品；活动信息覆盖：{m['activity_count']} 个商品。",
        f"- 样本格局：{m['market_structure']}。",
        "",
        "核心判断：这类搜索页不能只看谁销量高，更要看产品类型、标题词根、价格带、主图承诺和活动信息有没有形成同质化。如果同质化已经很高，新链接第一轮不要先追最低价，而要先确定自己在搜索页回答哪个问题。",
        "",
        "## 02 样本覆盖与数据质量",
        "",
        md_table(["文件", "行数"], [[r["file"], r["rows"]] for r in s["file_stats"]]),
        "",
        "## 03 市场结构扫描",
        "",
        "先把搜索页里的商品分成几类，判断这个关键词下到底在卖什么，而不是只看泛泛的类目词。",
        "",
        md_table(
            ["产品类型", "商品数", "占比", "样本销量合计", "中位价", "样例标题"],
            [[r["type"], r["count"], r["share"], num(r["sales_sum"]), money(r["median_price"]), r["sample_title"][:40]] for r in analysis["product_types"]],
        ),
        "",
        "## 04 头腰尾销量分层",
        "",
        "这里的销量来自导出表里的付款/销量文本，只用于样本内相对比较。",
        "",
        md_table(
            ["层级", "商品数", "样本销量占比", "销量中位数", "价格中位数", "该层级怎么用"],
            [[r["layer"], r["count"], r["sales_share"], num(r["sales_median"]), money(r["price_median"]), r["note"]] for r in analysis["sales_layers"]],
        ),
        "",
        layer_compare_line,
        "",
        "## 05 价格-销量分布",
        "",
        md_table(
            ["价格带", "范围", "商品数", "占比", "样本销量合计", "平均销量"],
            [[r["band"], r["range"], r["count"], r["share"], num(r["sales_sum"]), num(r["avg_sales"])] for r in analysis["price_bands"]],
        ),
        "",
        "运营判断：价格带不是让你直接跟价，而是判断每个 SKU 应该承担什么任务。低价款负责被看见，主推款负责讲清价值，形象款负责抬高认知。",
        "",
        "## 06 店铺集中度与所在地",
        "",
        f"当前样本店铺 HHI 约为 {m['shop_hhi']:.0f}。这个数只用于判断样本里的店铺集中度，不能等同于平台全类目集中度。",
        "",
        md_table(
            ["店铺", "商品数", "占比", "样本销量合计"],
            [[r["name"], r["count"], r["share"], num(r["sales_sum"])] for r in analysis["top_shops"][:8]],
        ),
        "",
        md_table(
            ["所在地", "商品数", "占比", "样本销量合计"],
            [[r["name"], r["count"], r["share"], num(r["sales_sum"])] for r in analysis["top_locations"][:8]],
        ),
        "",
        location_compare_line,
        "",
        "## 07 标题高频词与卖点打法",
        "",
        md_table(
            ["词根/表达", "出现商品数", "覆盖率", "平均价格", "平均销量", "样例标题"],
            [[r["term"], r["count"], r["coverage"], money(r["avg_price"]), num(r["avg_sales"]), r["sample_title"][:36]] for r in analysis["terms"][:16]],
        ),
        "",
        "准入词要保留，但不要把主图和标题都写成词根堆叠。真正要拆的是：这些词分别在回答搭建方式、天气能力、容量人数、场景还是价格。",
        "",
        "## 08 营销话术与活动标签",
        "",
        md_table(
            ["活动/话术", "出现商品数", "覆盖率", "样本销量合计", "样例活动信息"],
            [[r["term"], r["count"], r["coverage"], num(r["sales_sum"]), r["sample_activity"][:42]] for r in analysis["activities"]],
        ),
        "",
        "活动信息可以提高搜索页利益感，但如果所有人都在写券、包邮、退货宝，主图第一眼更要把产品选择理由讲清楚。",
        "",
        "## 09 头部爆款 TOP10",
        "",
        md_table(
            ["排名", "商品类型", "价格", "销量文本", "店铺", "所在地", "标题"],
            [[r["rank"], r["type"], money(r["price"]), r["sales_text"], r["shop"], r["location"], r["title"][:42]] for r in analysis["top_items"]],
        ),
        "",
        "TOP10 的价值不是让你照抄，而是判断头部商品把搜索页第一眼押在了什么问题上：速开、过夜、防晒、容量、品牌还是低价。",
        "",
        "## 10 选中竞品快拆",
        "",
        f"- 样本内销量靠前商品：{top.get('title', '缺失')}",
        f"- 店铺：{top.get('shop', '缺失')}；价格：{money(top.get('price'))} 元；销量文本：{top.get('sales_text', '缺失')}",
        f"- 商品类型判断：{top.get('type', '缺失')}",
        f"- 标签/规格线索：{top.get('tags', '缺失') or '缺失'}",
        f"- 活动信息：{top.get('activity', '缺失') or '缺失'}",
        "",
        "当前输入只能支持搜索结果页快拆，还不能像完整竞品报告那样拆 SKU图、详情页17屏、评论VOC和问大家。要做到那一层，需要继续补充详情页图片、评价、问大家和SKU图。",
        "",
        "## 11 机会点与风险提示",
        "",
        "### 机会点",
        "",
    ]
    for row in analysis["opportunities"]:
        lines += [
            f"- {row['name']}：{row['evidence']} 动作：{row['action']}",
        ]
    lines += [
        "",
        "### 风险提示",
        "",
    ]
    for row in analysis["risks"]:
        lines += [
            f"- {row['name']}：{row['evidence']} 控制：{row['control']}",
        ]
    lines += [
        "",
        "## 12 第一轮经营动作",
        "",
    ]
    for action in analysis["actions"]:
        lines += [
            f"### {action['line']}",
            "",
            f"- 诊断：{action['diagnosis']}",
            f"- 动作：{action['action']}",
            "",
        ]
    lines += [
        "## 13 下一步补数清单",
        "",
        "- 如果要做完整竞品拆解：补 TOP3 商品详情页图片、SKU图、主图视频、评价和问大家。",
        "- 如果要接主图优化：用本报告的 TOP10 商品主图链接交给主图洞察 Skill，继续拆视觉标签矩阵和点击缺口。",
        "- 如果要做自家链接方案：补自家商品成本、SKU、当前主图、详情页和评价反馈，再生成标题/主图/SKU测试 Brief。",
        "",
        "## 14 数据边界",
        "",
    ]
    for boundary in analysis["boundaries"]:
        lines.append(f"- {boundary}")
    lines.append("")
    return "\n".join(lines)

def html_table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    body = []
    for row in rows:
        body.append("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in row) + "</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"

def css_var_color(index: int) -> str:
    return f"var(--chart-{index % 8 + 1})"

def donut_chart(rows: list[dict], label_key: str, percent_key: str, *, limit: int = 8) -> str:
    items = rows[:limit]
    if not items:
        return '<p class="note">暂无可绘制数据。</p>'
    cursor = 0.0
    segments = []
    legend = []
    for idx, row in enumerate(items):
        value = max(0.0, percent_number(row.get(percent_key)))
        end = min(100.0, cursor + value)
        color = css_var_color(idx)
        segments.append(f"{color} {cursor:.2f}% {end:.2f}%")
        cursor = end
        label = html.escape(str(row.get(label_key, "缺失")))
        display = html.escape(str(row.get(percent_key, "0%")))
        legend.append(f'<span><i style="background:{color};"></i>{label}<b>{display}</b></span>')
    if cursor < 100:
        segments.append(f"var(--chart-rest) {cursor:.2f}% 100%")
    return f'<div class="donut-wrap"><div class="donut" style="background:conic-gradient({", ".join(segments)});"><div>{len(items)}类</div></div><div class="donut-legend">{"".join(legend)}</div></div>'

def stacked_sales_layer_chart(rows: list[dict]) -> str:
    items = [row for row in rows if (row.get("sales_sum") or 0) > 0]
    if not items:
        return '<p class="note">暂无可绘制数据。</p>'
    segments = []
    legend = []
    for idx, row in enumerate(items):
        width = percent_number(row.get("sales_share"))
        color = css_var_color(idx)
        label = html.escape(str(row.get("layer", "")))
        count = html.escape(str(row.get("count", 0)))
        sales = html.escape(num(float(row.get("sales_sum") or 0)))
        share = html.escape(str(row.get("sales_share", "")))
        segment_label = f"{label} {share}" if width >= 10 else ""
        segments.append(
            f'<div class="stacked-seg" style="width:{max(width, 2):.1f}%;background:{color};" title="{label} · {count}个商品 · {sales}销量 · {share}">{segment_label}</div>'
        )
        legend.append(f'<span><i style="background:{color};"></i>{label} · {count}个商品 · {sales}销量 · {share}</span>')
    return f'<div class="stacked-bar">{"".join(segments)}</div><div class="stacked-legend">{"".join(legend)}</div>'

def bar_chart(rows: list[dict], label_key: str, value_key: str, *, limit: int = 8, value_formatter=str, color: str = "#2563eb") -> str:
    items = rows[:limit]
    if not items:
        return '<p class="note">暂无可绘制数据。</p>'
    max_value = max((float(row.get(value_key) or 0) for row in items), default=0)
    out = ['<div class="bar-list">']
    for row in items:
        value = float(row.get(value_key) or 0)
        width = 0 if not max_value else value / max_value * 100
        label = html.escape(str(row.get(label_key, "")))
        display = html.escape(str(value_formatter(value)))
        out.append(
            f'<div class="bar-row"><span>{label}</span><div class="bar-track"><div class="bar-fill" style="width:{width:.1f}%;background:{color};"></div></div><b>{display}</b></div>'
        )
    out.append("</div>")
    return "".join(out)

def column_chart(rows: list[dict], label_key: str, value_key: str, *, limit: int = 8, value_formatter=str) -> str:
    items = rows[:limit]
    values = [float(row.get(value_key) or 0) for row in items]
    max_value = max(values) if values else 0
    if max_value <= 0:
        return '<p class="note">暂无可绘制数据。</p>'
    out = ['<div class="column-chart">']
    for idx, (row, value) in enumerate(zip(items, values)):
        height = clamp_pct(value / max_value * 100)
        label = html.escape(str(row.get(label_key, "缺失")))
        display = html.escape(str(value_formatter(value)))
        out.append(
            f'<div class="col-item"><div class="col-value">{display}</div>'
            f'<div class="col-track"><div class="col-fill" style="height:{height:.1f}%;background:{css_var_color(idx)};"></div></div>'
            f'<div class="col-label">{label}</div></div>'
        )
    out.append("</div>")
    return "".join(out)

def line_chart(rows: list[dict], label_key: str, value_key: str, *, value_formatter=str) -> str:
    items = rows[:8]
    values = [float(row.get(value_key) or 0) for row in items]
    if not values or max(values) <= 0:
        return '<p class="note">暂无可绘制数据。</p>'
    width, height = 680, 220
    pad_l, pad_r, pad_t, pad_b = 50, 24, 18, 46
    plot_w, plot_h = width - pad_l - pad_r, height - pad_t - pad_b
    max_value = max(values)
    points = []
    for idx, value in enumerate(values):
        x = pad_l + (plot_w * idx / max(1, len(values) - 1))
        y = pad_t + plot_h - (value / max_value * plot_h)
        points.append((x, y, value, str(items[idx].get(label_key, ""))))
    path = " ".join(("M" if idx == 0 else "L") + f"{x:.1f},{y:.1f}" for idx, (x, y, _, _) in enumerate(points))
    circles = []
    labels = []
    for x, y, value, label in points:
        circles.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" />')
        circles.append(f'<text class="point-value" x="{x:.1f}" y="{y-10:.1f}" text-anchor="middle">{html.escape(str(value_formatter(value)))}</text>')
        labels.append(f'<text class="axis-label" x="{x:.1f}" y="{height-18}" text-anchor="middle">{html.escape(label)}</text>')
    return f'''
    <svg class="line-chart" viewBox="0 0 {width} {height}" role="img" aria-label="价格带效率折线图">
      <line class="axis" x1="{pad_l}" y1="{height-pad_b}" x2="{width-pad_r}" y2="{height-pad_b}" />
      <line class="axis" x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{height-pad_b}" />
      <path class="line-path" d="{path}" />
      {"".join(circles)}
      {"".join(labels)}
    </svg>'''

def bubble_chart(rows: list[dict], label_key: str, percent_key: str, *, limit: int = 12) -> str:
    items = rows[:limit]
    if not items:
        return '<p class="note">暂无可绘制数据。</p>'
    out = ['<div class="bubble-cloud">']
    for idx, row in enumerate(items):
        value = percent_number(row.get(percent_key))
        size = 58 + min(86, value * 0.9)
        label = html.escape(str(row.get(label_key, "")))
        display = html.escape(str(row.get(percent_key, "")))
        out.append(f'<div class="bubble" style="width:{size:.0f}px;height:{size:.0f}px;background:{css_var_color(idx)};"><strong>{label}</strong><span>{display}</span></div>')
    out.append("</div>")
    return "".join(out)

def tag_heat_chart(rows: list[dict], label_key: str, percent_key: str, *, limit: int = 10) -> str:
    items = rows[:limit]
    if not items:
        return '<p class="note">暂无可绘制数据。</p>'
    out = ['<div class="tag-heat">']
    for idx, row in enumerate(items):
        value = percent_number(row.get(percent_key))
        label = html.escape(str(row.get(label_key, "")))
        display = html.escape(str(row.get(percent_key, "")))
        out.append(f'<span style="--heat:{value/100:.2f};border-color:{css_var_color(idx)};"><b>{label}</b>{display}</span>')
    out.append("</div>")
    return "".join(out)

def scatter_chart(products: list[dict], *, limit: int = 160) -> str:
    points = [p for p in products if p.get("price") is not None and p.get("sales_value") is not None]
    if not points:
        return '<p class="note">暂无可绘制数据。</p>'
    points = sorted(points, key=lambda p: p.get("sales_value") or 0, reverse=True)[:limit]
    width, height = 720, 280
    pad_l, pad_r, pad_t, pad_b = 58, 24, 24, 48
    plot_w, plot_h = width - pad_l - pad_r, height - pad_t - pad_b
    min_price = min(p.get("price") or 0 for p in points)
    max_price = max(p.get("price") or 0 for p in points)
    max_sales = max(p.get("sales_value") or 0 for p in points)
    min_sales = min(p.get("sales_value") or 0 for p in points)
    def x_pos(price: float) -> float:
        if max_price == min_price:
            return pad_l + plot_w / 2
        return pad_l + (price - min_price) / (max_price - min_price) * plot_w
    def y_pos(sales: float) -> float:
        if max_sales == min_sales:
            return pad_t + plot_h / 2
        return pad_t + plot_h - (sales - min_sales) / (max_sales - min_sales) * plot_h
    circles = []
    for product in points:
        sales = product.get("sales_value") or 0
        radius = 3.5 + min(9, math.sqrt(max(sales, 0)) / math.sqrt(max_sales or 1) * 9)
        title = html.escape((product.get("title") or "")[:70])
        price = product.get("price") or 0
        label = f"{money(price)}元 / {num(sales)} / {title}"
        circles.append(
            f'<circle cx="{x_pos(price):.1f}" cy="{y_pos(sales):.1f}" r="{radius:.1f}">'
            f'<title>{html.escape(label)}</title></circle>'
        )
    return f'''
    <svg class="scatter-chart" viewBox="0 0 {width} {height}" role="img" aria-label="价格销量散点图">
      <line class="axis" x1="{pad_l}" y1="{height-pad_b}" x2="{width-pad_r}" y2="{height-pad_b}" />
      <line class="axis" x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{height-pad_b}" />
      <text class="axis-label" x="{pad_l}" y="{height-16}" text-anchor="start">低价 {money(min_price)}元</text>
      <text class="axis-label" x="{width-pad_r}" y="{height-16}" text-anchor="end">高价 {money(max_price)}元</text>
      <text class="axis-label" x="{pad_l+4}" y="{pad_t+10}" text-anchor="start">高销量 {num(max_sales)}</text>
      {"".join(circles)}
    </svg>'''

def mini_insights(analysis: dict) -> dict[str, str]:
    metrics = analysis["metrics"]
    product_types = analysis["product_types"]
    layers = analysis["sales_layers"]
    price_bands_data = analysis["price_bands"]
    top_terms = analysis["terms"][:5]
    activities = analysis["activities"][:4]
    top_share_type = max(product_types, key=lambda r: r.get("count") or 0) if product_types else {}
    top_sales_type = max(product_types, key=lambda r: r.get("sales_sum") or 0) if product_types else {}
    head = next((r for r in layers if r.get("layer") == "头部"), {})
    best_band = max(price_bands_data, key=lambda r: r.get("avg_sales") or 0) if price_bands_data else {}
    return {
        "structure": f"当前样本不是一个均匀类目，占比最高的是 {top_share_type.get('type', '待判断')}，样本销量贡献更靠前的是 {top_sales_type.get('type', '待判断')}。这里要先判断你要切的是主流供给，还是高销量答案，再决定主图第一屏讲什么。",
        "layers": f"头部 {head.get('count', 0)} 个商品贡献 {head.get('sales_share', '缺失')} 的样本销量，说明这个关键词下存在明显头部虹吸；腰尾部要看差异化切口，不要照抄头部全部表达。",
        "price": f"样本内平均销量最高的是 {best_band.get('band', '待判断')}，价格区间 {best_band.get('range', '缺失')} 元。但这不是利润结论，只说明搜索页当前销量集中在这个价格段。",
        "shop": f"店铺 HHI 约 {metrics.get('shop_hhi', 0):.0f}，整体仍偏分散。分散市场不代表好做，代表同质化表达会更多，需要靠图、词、SKU角色先做区分。",
        "terms": f"高频词 {'、'.join(r['term'] for r in top_terms)} 已经是准入词，不是差异化。标题和主图要回答这些词背后的购买问题，而不是继续堆词。",
        "activity": f"活动标签 {'、'.join(r['term'] for r in activities) if activities else '缺失'} 出现频繁，促销只能做辅助，不能替代产品理由。",
    }

def diagnosis_card(analysis: dict, module: str) -> str:
    card = next((row for row in analysis.get("analysis_cards", []) if row.get("module") == module), None)
    if not card:
        return ""
    return (
        '<div class="diagnosis-card">'
        f'<div><b>数据发现</b><p>{html.escape(card["finding"])}</p></div>'
        f'<div><b>经营解释</b><p>{html.escape(card["meaning"])}</p></div>'
        f'<div><b>可执行动作</b><p>{html.escape(card["action"])}</p></div>'
        '</div>'
    )

def insight_box(title: str, summary: str, meaning: str, action: str = "") -> str:
    parts = [
        '<div class="insight-box">',
        f'<b>💡 {html.escape(title)}</b>',
        f'<p>{html.escape(summary)}</p>',
        f'<p>{html.escape(meaning)}</p>',
    ]
    if action:
        parts.append(f'<p><strong>动作建议：</strong>{html.escape(action)}</p>')
    parts.append('</div>')
    return "".join(parts)

def layer_compare_html(analysis: dict) -> str:
    data = analysis.get("layer_compare") or {}
    if not data:
        return ""
    return insight_box("看这张图能看出什么", data["summary"], data["meaning"], data["action"])

def location_compare_html(analysis: dict) -> str:
    data = analysis.get("location_compare") or {}
    if not data:
        return ""
    top = data["top"]
    other = data["other"]
    rows = [
        ["对比维度", data["top_name"], data["other_name"]],
        ["商品数量", top["count"], other["count"]],
        ["均价", money(top["avg_price"]), money(other["avg_price"])],
        ["天猫占比", top["tmall_share"], other["tmall_share"]],
        ["单品均销量", num(top["avg_sales"]), num(other["avg_sales"])],
    ]
    table = html_table(rows[0], rows[1:])
    return (
        '<div class="compare-block">'
        '<div class="chart-title">主产区 vs 其他地区对比</div>'
        f'{table}'
        f'{insight_box("对比小结", data["summary"], data["meaning"], data["action"])}'
        '</div>'
    )

def term_pills_html(analysis: dict, limit: int = 30) -> str:
    terms = analysis.get("terms") or []
    if not terms:
        return ""
    chips = []
    for idx, row in enumerate(terms[:limit], 1):
        strong = " hot" if idx <= 5 else ""
        chips.append(
            f'<span class="term-pill{strong}">{html.escape(str(row["term"]))} '
            f'<b>×{int(row.get("count") or 0)}</b></span>'
        )
    return (
        '<div class="term-pills">'
        '<div class="chart-title">标题高频词 · 看对手在强调什么</div>'
        f'<div class="pill-rack">{"".join(chips)}</div>'
        '</div>'
    )

def build_html(analysis: dict) -> str:
    """v0.2 fuller report template."""
    m = analysis["metrics"]
    s = analysis["stats"]
    top = analysis["top_items"][0] if analysis["top_items"] else {}
    keyword = html.escape(analysis["keyword"])
    cards = [
        ("原始行数", s["raw_rows"]),
        ("去重商品", s["unique_products"]),
        ("重复行", s["duplicate_rows"]),
        ("店铺数", m["shop_count"]),
        ("价格中位数", money(m["price_median"])),
        ("活动覆盖", m["activity_count"]),
    ]
    card_html = "".join(f'<div class="metric"><b>{html.escape(str(v))}</b><span>{html.escape(k)}</span></div>' for k, v in cards)
    dashboard_cards_html = "".join(
        f'<div class="metric-card"><span>{html.escape(k)}</span><strong>{html.escape(str(v))}</strong><small>当前导出样本</small></div>'
        for k, v in cards[:4]
    )
    product_type_chart = donut_chart(analysis["product_types"], "type", "share", limit=8)
    sales_layer_chart = stacked_sales_layer_chart(analysis["sales_layers"])
    scatter = scatter_chart(analysis["products"])
    price_chart = line_chart(analysis["price_bands"], "band", "avg_sales", value_formatter=num)
    shop_chart = bar_chart(analysis["top_shops"], "name", "count", limit=8, value_formatter=lambda v: f"{int(v)} 个", color="#0f8b8d")
    location_chart = column_chart(analysis["top_locations"], "name", "count", limit=8, value_formatter=lambda v: f"{int(v)} 个")
    term_chart = bubble_chart(analysis["terms"], "term", "coverage", limit=12)
    activity_chart = tag_heat_chart(analysis["activities"], "term", "coverage", limit=8)
    diag_structure = diagnosis_card(analysis, "市场结构")
    diag_layers = diagnosis_card(analysis, "销量分层")
    diag_price = diagnosis_card(analysis, "价格带")
    diag_shop = diagnosis_card(analysis, "店铺格局")
    diag_terms = diagnosis_card(analysis, "词根打法")
    diag_activity = diagnosis_card(analysis, "活动标签")
    layer_compare = layer_compare_html(analysis)
    location_compare = location_compare_html(analysis)
    term_pills = term_pills_html(analysis)
    nav_items = [
        ("样本", "c2"), ("结构", "c3"), ("分层", "c4"), ("价格", "c5"), ("词根", "c7"),
        ("活动", "c8"), ("TOP10", "c9"), ("机会", "c11"), ("动作", "c12"),
    ]
    nav_html = "".join(f'<a href="#{anchor}">{label}</a>' for label, anchor in nav_items)
    opportunity_html = "".join(
        f'<div class="point"><strong>{html.escape(row["name"])}</strong><p>{html.escape(row["evidence"])}</p><p>{html.escape(row["action"])}</p></div>'
        for row in analysis["opportunities"]
    )
    risk_html = "".join(
        f'<div class="point risk"><strong>{html.escape(row["name"])}</strong><p>{html.escape(row["evidence"])}</p><p>{html.escape(row["control"])}</p></div>'
        for row in analysis["risks"]
    )
    action_html = "".join(
        f'<div class="action"><strong>{html.escape(a["line"])}</strong><p>{html.escape(a["diagnosis"])}</p><p>{html.escape(a["action"])}</p></div>'
        for a in analysis["actions"]
    )
    boundary_html = "".join(f"<li>{html.escape(b)}</li>" for b in analysis["boundaries"])
    top_type = analysis["product_types"][0]["type"] if analysis["product_types"] else "待判断"
    top_term = analysis["terms"][0]["term"] if analysis["terms"] else "待判断"
    top_layer = next((row for row in analysis["sales_layers"] if row.get("layer") == "头部"), {})
    top_layer_summary = f'{top_layer.get("count", 0)} 个商品贡献 {top_layer.get("sales_share", "缺失")} 销量'
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{keyword} 搜索结果页竞品洞察报告</title>
<style>
:root {{ --ink:#1f2933; --muted:#64748b; --line:#dbe4ea; --bg:#f4f7f6; --card:#ffffff; --deep:#102a43; --accent:#0f8b8d; --soft:#e6f4f1; --warn:#fff7ed; --danger:#7f1d1d; --chart-1:#0f8b8d; --chart-2:#2563eb; --chart-3:#f59e0b; --chart-4:#64748b; --chart-5:#14b8a6; --chart-6:#7c3aed; --chart-7:#dc2626; --chart-8:#84cc16; --chart-rest:#e5edf0; }}
* {{ box-sizing:border-box; }}
html {{ scroll-behavior:smooth; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font-family:"Microsoft YaHei","PingFang SC",Arial,sans-serif; line-height:1.72; }}
.wrap {{ max-width:1460px; margin:0 auto; padding:36px 28px 60px; }}
.hero {{ display:grid; grid-template-columns:minmax(460px,.8fr) minmax(780px,1.2fr); gap:36px; align-items:stretch; min-height:620px; background:linear-gradient(135deg,#102a43,#163954 58%,#0f4f50); color:#fff; border-radius:18px; padding:48px 42px; margin-bottom:16px; box-shadow:0 24px 68px rgba(16,42,67,.2); }}
.hero-story {{ min-width:0; padding-top:8px; display:flex; flex-direction:column; justify-content:center; }}
.eyebrow {{ display:inline-flex; width:fit-content; padding:9px 13px; border:1px solid rgba(214,232,245,.18); border-radius:8px; background:rgba(255,255,255,.06); color:#d7ebf7; font-size:15px; font-weight:800; margin-bottom:20px; }}
h1 {{ font-size:38px; line-height:1.24; margin:0 0 16px; letter-spacing:.2px; }}
.hero p {{ margin:0; color:#d9ece9; font-size:18px; line-height:1.9; max-width:900px; }}
.hero-tags {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:24px; }}
.hero-tags span {{ padding:9px 13px; border:1px solid rgba(214,232,245,.2); border-radius:8px; background:rgba(255,255,255,.07); color:#d7ebf7; font-size:14px; font-weight:800; }}
.hero-focus {{ display:grid; gap:14px; margin-top:28px; }}
.focus-card {{ padding:18px 20px; border:1px solid rgba(214,232,245,.16); border-radius:10px; background:rgba(255,255,255,.07); }}
.focus-card b {{ display:block; color:#fff; font-size:16px; }}
.focus-card span {{ display:block; margin-top:7px; color:#d9ece9; font-size:15px; line-height:1.7; }}
.dashboard-board {{ min-width:0; padding:32px; color:var(--ink); background:rgba(255,255,255,.96); border:1px solid rgba(214,232,245,.4); border-radius:14px; box-shadow:0 20px 48px rgba(10,25,42,.22); }}
.dashboard-title {{ display:flex; justify-content:space-between; gap:16px; align-items:flex-start; margin-bottom:18px; }}
.dashboard-title span {{ display:block; color:var(--accent); font-size:13px; font-weight:900; }}
.dashboard-title strong {{ display:block; margin-top:6px; color:var(--deep); font-size:34px; line-height:1.16; }}
.dashboard-title em {{ flex:0 0 auto; padding:6px 10px; border:1px solid var(--line); border-radius:7px; color:var(--muted); font-style:normal; font-size:12px; font-weight:800; }}
.metric-grid {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:14px; }}
.metric-card {{ min-height:112px; padding:18px; background:#f4f8fb; border:1px solid var(--line); border-radius:10px; }}
.metric-card span {{ display:block; color:var(--muted); font-size:13px; font-weight:700; }}
.metric-card strong {{ display:block; margin-top:6px; color:var(--deep); font-size:31px; line-height:1.1; }}
.metric-card small {{ display:block; margin-top:7px; color:var(--muted); font-size:12px; line-height:1.35; }}
.dashboard-visuals {{ display:grid; grid-template-columns:minmax(0,.95fr) minmax(0,1.05fr); gap:14px; margin-top:14px; }}
.dash-panel {{ min-width:0; overflow:hidden; padding:18px; background:#fff; border:1px solid var(--line); border-radius:10px; }}
.panel-head {{ display:flex; justify-content:space-between; gap:10px; margin-bottom:10px; }}
.panel-head b {{ color:var(--deep); font-size:14px; }}
.panel-head span {{ color:var(--muted); font-size:12px; }}
.dashboard-board > .note {{ margin:10px 0 0; color:#6b7f90; }}
.nav {{ position:sticky; top:0; z-index:5; display:flex; gap:8px; overflow:auto; padding:10px 0; background:var(--bg); }}
.nav a {{ flex:0 0 auto; color:#135e61; background:#fff; border:1px solid var(--line); border-radius:999px; padding:6px 12px; text-decoration:none; font-size:13px; }}
.metrics {{ display:grid; grid-template-columns:repeat(6,1fr); gap:12px; margin:16px 0 20px; }}
.metric {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; box-shadow:0 8px 20px rgba(15,35,45,.04); }}
.metric b {{ display:block; font-size:24px; color:var(--accent); line-height:1.1; margin-bottom:6px; }}
.metric span {{ color:var(--muted); font-size:12px; }}
.section {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:24px 26px; margin:16px 0; }}
h2 {{ font-size:20px; margin:0 0 14px; color:var(--deep); }}
p {{ margin:8px 0; }}
.lead {{ background:var(--soft); border-left:4px solid var(--accent); border-radius:10px; padding:14px 16px; color:#164e52; }}
.note {{ color:var(--muted); font-size:13px; }}
table {{ width:100%; border-collapse:collapse; margin:10px 0; table-layout:fixed; }}
th {{ background:#eef6f4; color:#135e61; font-size:13px; text-align:left; padding:10px; border-bottom:1px solid var(--line); }}
td {{ padding:10px; border-bottom:1px solid #eef2f5; font-size:13px; vertical-align:top; word-break:break-word; }}
.grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; }}
.point,.action {{ background:#fbfdfc; border:1px solid #d5e8e2; border-radius:12px; padding:15px; }}
.point strong,.action strong {{ color:var(--accent); font-size:15px; }}
.point p,.action p {{ margin:7px 0 0; font-size:14px; }}
.risk strong {{ color:var(--danger); }}
.competitor {{ background:#f8fafc; border:1px solid var(--line); border-radius:12px; padding:16px; }}
.boundary {{ background:var(--warn); border-color:#fed7aa; }}
.boundary li {{ margin:6px 0; }}
.chart-panel {{ background:#f8fafc; border:1px solid var(--line); border-radius:12px; padding:16px; margin:12px 0 16px; }}
.chart-title {{ font-size:14px; font-weight:700; color:var(--deep); margin-bottom:10px; }}
.chart-bars {{ display:flex; flex-direction:column; gap:9px; }}
.bar-row {{ display:grid; grid-template-columns:150px 1fr 72px; gap:10px; align-items:center; }}
.bar-label {{ font-size:13px; color:var(--ink); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }}
.bar-track {{ height:12px; background:#e5edf0; border-radius:999px; overflow:hidden; }}
.bar-fill {{ height:100%; border-radius:999px; }}
.bar-value {{ font-size:12px; color:var(--muted); text-align:right; }}
.stacked-bar {{ display:flex; overflow:hidden; min-height:38px; border-radius:999px; background:var(--chart-rest); margin:8px 0 12px; box-shadow:inset 0 0 0 1px rgba(16,42,67,.06); }}
.stacked-seg {{ display:flex; align-items:center; justify-content:center; min-width:38px; color:#fff; font-size:12px; font-weight:700; white-space:nowrap; text-shadow:0 1px 1px rgba(16,42,67,.25); }}
.stacked-legend {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px 12px; color:var(--muted); font-size:12px; }}
.stacked-legend span {{ display:inline-flex; align-items:center; gap:6px; min-width:0; }}
.stacked-legend i {{ width:10px; height:10px; border-radius:50%; display:inline-block; flex:0 0 auto; }}
.analysis-box {{ background:var(--soft); border-left:4px solid var(--accent); border-radius:10px; padding:12px 14px; margin:10px 0 14px; color:#164e52; }}
.analysis-box b {{ display:block; margin-bottom:4px; color:var(--deep); }}
.diagnosis-card {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin:12px 0 16px; }}
.diagnosis-card div {{ background:#f8fafc; border:1px solid var(--line); border-radius:12px; padding:14px; }}
.diagnosis-card b {{ display:block; color:var(--accent); font-size:13px; margin-bottom:6px; }}
.diagnosis-card p {{ margin:0; font-size:14px; line-height:1.65; }}
.insight-box {{ margin:16px 0; padding:18px 20px; border-left:5px solid var(--chart-2); border-radius:10px; background:#eaf3ff; color:#102a43; box-shadow:0 10px 24px rgba(37,99,235,.08); }}
.insight-box b {{ display:block; margin-bottom:8px; color:#0b2e63; font-size:16px; }}
.insight-box p {{ margin:8px 0 0; }}
.compare-block {{ margin:16px 0; }}
.term-pills {{ margin:14px 0 16px; padding:18px; border:1px solid var(--line); border-radius:12px; background:#fff; }}
.pill-rack {{ display:flex; flex-wrap:wrap; gap:10px; margin-top:14px; }}
.term-pill {{ display:inline-flex; align-items:center; gap:4px; padding:9px 14px; border-radius:999px; background:#eef3f7; border:1px solid #dbe4ea; color:#0b3a67; font-weight:700; box-shadow:0 4px 10px rgba(16,42,67,.05); }}
.term-pill b {{ color:#174ea6; font-size:16px; }}
.term-pill.hot {{ background:#eaf2ff; color:#0d3f8f; border-color:#cdddf8; }}
.donut-wrap {{ display:grid; grid-template-columns:180px 1fr; gap:18px; align-items:center; }}
.donut {{ width:168px; height:168px; border-radius:50%; display:grid; place-items:center; position:relative; box-shadow:inset 0 0 0 1px rgba(16,42,67,.08); }}
.donut::after {{ content:""; position:absolute; width:94px; height:94px; border-radius:50%; background:#f8fafc; box-shadow:0 0 0 1px var(--line); }}
.donut div {{ position:relative; z-index:1; font-weight:800; color:var(--deep); }}
.donut-legend {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px 14px; }}
.donut-legend span {{ display:flex; align-items:center; gap:7px; font-size:13px; color:var(--ink); }}
.donut-legend i {{ width:10px; height:10px; border-radius:50%; flex:0 0 auto; }}
.donut-legend b {{ margin-left:auto; color:var(--muted); font-weight:600; }}
.dashboard-board .donut-wrap {{ grid-template-columns:156px minmax(0,1fr); gap:14px; }}
.dashboard-board .donut {{ width:148px; height:148px; }}
.dashboard-board .donut::after {{ width:84px; height:84px; }}
.dashboard-board .donut-legend {{ grid-template-columns:1fr; gap:7px; }}
.dashboard-board .donut-legend span {{ font-size:13px; }}
.dashboard-board .stacked-bar {{ min-height:42px; }}
.dashboard-board .stacked-seg {{ font-size:12px; min-width:34px; }}
.dashboard-board .stacked-legend {{ grid-template-columns:1fr; gap:7px; font-size:13px; }}
.column-chart {{ display:flex; align-items:end; gap:12px; min-height:220px; padding:8px 4px 0; }}
.col-item {{ flex:1; min-width:52px; display:flex; flex-direction:column; align-items:center; gap:6px; }}
.col-track {{ height:150px; width:26px; border-radius:999px; background:#e5edf0; display:flex; align-items:end; overflow:hidden; }}
.col-fill {{ width:100%; border-radius:999px 999px 0 0; min-height:2px; }}
.col-value {{ font-size:12px; color:var(--muted); height:18px; }}
.col-label {{ font-size:12px; color:var(--ink); text-align:center; line-height:1.25; max-width:72px; }}
.line-chart {{ width:100%; height:auto; display:block; }}
.line-chart .axis,.scatter-chart .axis {{ stroke:#cbd5df; stroke-width:1; }}
.line-path {{ fill:none; stroke:var(--chart-2); stroke-width:3; stroke-linecap:round; stroke-linejoin:round; }}
.line-chart circle {{ fill:var(--chart-2); stroke:#fff; stroke-width:2; }}
.scatter-chart {{ width:100%; height:auto; display:block; }}
.scatter-chart circle {{ fill:var(--chart-1); fill-opacity:.58; stroke:#fff; stroke-width:1.5; }}
.axis-label,.point-value {{ font-size:12px; fill:var(--muted); }}
.point-value {{ fill:var(--deep); font-weight:700; }}
.bubble-cloud {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:center; padding:8px 0; }}
.bubble {{ border-radius:50%; color:#fff; display:flex; flex-direction:column; justify-content:center; align-items:center; text-align:center; box-shadow:0 8px 18px rgba(15,35,45,.08); }}
.bubble strong {{ font-size:14px; line-height:1.1; }}
.bubble span {{ font-size:12px; opacity:.9; margin-top:4px; }}
.tag-heat {{ display:flex; flex-wrap:wrap; gap:10px; }}
.tag-heat span {{ display:inline-flex; gap:8px; align-items:center; border:1px solid; border-radius:999px; padding:9px 13px; background:rgba(245,158,11,calc(.08 + var(--heat) * .22)); color:var(--deep); font-size:13px; }}
.tag-heat b {{ font-size:14px; }}
@media(max-width:1180px) {{ .hero {{ grid-template-columns:1fr; }} .dashboard-visuals {{ grid-template-columns:1fr 1fr; }} }}
@media(max-width:1000px) {{ .dashboard-visuals {{ grid-template-columns:1fr; }} .metric-grid {{ grid-template-columns:repeat(2,minmax(0,1fr)); }} }}
@media(max-width:900px) {{ .metrics {{ grid-template-columns:repeat(2,1fr); }} .grid2,.diagnosis-card {{ grid-template-columns:1fr; }} .hero {{ padding:24px 22px; }} table {{ table-layout:auto; }} }}
@media(max-width:680px) {{ .bar-row {{ grid-template-columns:96px 1fr 56px; }} .bar-label {{ font-size:12px; }} .donut-wrap {{ grid-template-columns:1fr; }} .donut {{ margin:0 auto; }} .donut-legend {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<main class="wrap">
  <section class="hero">
    <div class="hero-story">
      <div class="eyebrow">搜索结果页竞品洞察 Skill</div>
      <h1>{keyword} 搜索结果页竞品洞察报告</h1>
      <p>把店透视导出的商品列表先拆成市场结构、销量分层、价格带、词根打法和活动信息，再判断第一轮经营动作。</p>
      <div class="hero-tags">
        <span>搜索页市场诊断</span><span>价格-销量关系</span><span>词根与卖点打法</span>
      </div>
      <div class="hero-focus">
        <div class="focus-card"><b>当前样本格局</b><span>{html.escape(m["market_structure"])}</span></div>
        <div class="focus-card"><b>先看哪里</b><span>不要只盯销量最高的商品，先判断搜索页里的主流供给、销量答案和同质化表达。</span></div>
        <div class="focus-card"><b>第一轮动作</b><span>从标题词根、主图第一屏、价格带角色和 TOP 商品拆解开始。</span></div>
      </div>
    </div>
    <div class="dashboard-board">
      <div class="dashboard-title">
        <div><span>搜索样本 Dashboard</span><strong>{s["unique_products"]} 个去重商品</strong></div>
        <em>当前样本</em>
      </div>
      <div class="metric-grid">{dashboard_cards_html}</div>
      <div class="dashboard-visuals">
        <div class="dash-panel"><div class="panel-head"><b>产品类型占比</b><span>{html.escape(str(top_type))}</span></div>{product_type_chart}</div>
        <div class="dash-panel"><div class="panel-head"><b>头腰尾销量分层</b><span>{html.escape(top_layer_summary)}</span></div>{sales_layer_chart}</div>
      </div>
      <p class="note">高频词第一位：{html.escape(str(top_term))}。结论只代表当前导出样本，不代表平台全量市场。</p>
    </div>
  </section>
  <nav class="nav">{nav_html}</nav>
  <section class="section" id="c1">
    <h2>01 关键数据速览</h2>
    <div class="lead">这类搜索页不能只看谁销量高，更要看产品类型、标题词根、价格带、主图承诺和活动信息有没有形成同质化。如果同质化已经很高，新链接第一轮不要先追最低价，而要先确定自己在搜索页回答哪个问题。</div>
    <p class="note">样本格局：{html.escape(m["market_structure"])}</p>
  </section>
  <section class="section" id="c2">
    <h2>02 样本覆盖与数据质量</h2>
    {html_table(["文件", "行数"], [[r["file"], r["rows"]] for r in s["file_stats"]])}
    <p class="note">原始 {s["raw_rows"]} 行，去重后 {s["unique_products"]} 个商品，重复 {s["duplicate_rows"]} 行。</p>
  </section>
  <section class="section" id="c3">
    <h2>03 市场结构扫描</h2>
    <p>先把搜索页里的商品分成几类，判断这个关键词下到底在卖什么，而不是只看泛泛的类目词。</p>
    <div class="chart-panel"><div class="chart-title">产品类型占比 · 环形图</div>{product_type_chart}</div>
    {diag_structure}
    {html_table(["产品类型", "商品数", "占比", "样本销量合计", "中位价", "样例标题"], [[r["type"], r["count"], r["share"], num(r["sales_sum"]), money(r["median_price"]), r["sample_title"][:42]] for r in analysis["product_types"]])}
  </section>
  <section class="section" id="c4">
    <h2>04 头腰尾销量分层</h2>
    <p class="note">销量来自导出表里的付款/销量文本，只用于样本内相对比较。</p>
    <div class="chart-panel"><div class="chart-title">头腰尾销量占比</div>{sales_layer_chart}</div>
    {diag_layers}
    {layer_compare}
    {html_table(["层级", "商品数", "样本销量占比", "销量中位数", "价格中位数", "该层级怎么用"], [[r["layer"], r["count"], r["sales_share"], num(r["sales_median"]), money(r["price_median"]), r["note"]] for r in analysis["sales_layers"]])}
  </section>
  <section class="section" id="c5">
    <h2>05 价格-销量分布</h2>
    <div class="chart-panel"><div class="chart-title">价格-销量散点图 · 找甜区和异常值</div>{scatter}</div>
    <div class="chart-panel"><div class="chart-title">各价格带平均销量 · 折线图</div>{price_chart}</div>
    {diag_price}
    {html_table(["价格带", "范围", "商品数", "占比", "样本销量合计", "平均销量"], [[r["band"], r["range"], r["count"], r["share"], num(r["sales_sum"]), num(r["avg_sales"])] for r in analysis["price_bands"]])}
    <p class="lead">价格带不是让你直接跟价，而是判断每个 SKU 应该承担什么任务。低价款负责被看见，主推款负责讲清价值，形象款负责抬高认知。</p>
  </section>
  <section class="section" id="c6">
    <h2>06 店铺集中度与所在地</h2>
    <p>当前样本店铺 HHI 约为 {m["shop_hhi"]:.0f}，只用于判断样本里的店铺集中度。</p>
    {diag_shop}
    <div class="grid2">
      <div class="chart-panel"><div class="chart-title">TOP 店铺商品数 · 横向排行</div>{shop_chart}</div>
      <div class="chart-panel"><div class="chart-title">所在地商品数 · 柱状图</div>{location_chart}</div>
    </div>
    {location_compare}
    {html_table(["店铺", "商品数", "占比", "样本销量合计"], [[r["name"], r["count"], r["share"], num(r["sales_sum"])] for r in analysis["top_shops"][:8]])}
    {html_table(["所在地", "商品数", "占比", "样本销量合计"], [[r["name"], r["count"], r["share"], num(r["sales_sum"])] for r in analysis["top_locations"][:8]])}
  </section>
  <section class="section" id="c7">
    <h2>07 标题高频词与卖点打法</h2>
    <div class="chart-panel"><div class="chart-title">标题/标签高频词覆盖率 · 气泡图</div>{term_chart}</div>
    {term_pills}
    {diag_terms}
    {html_table(["词根/表达", "出现商品数", "覆盖率", "平均价格", "平均销量", "样例标题"], [[r["term"], r["count"], r["coverage"], money(r["avg_price"]), num(r["avg_sales"]), r["sample_title"][:38]] for r in analysis["terms"][:16]])}
    <p>准入词要保留，但不要把主图和标题都写成词根堆叠。真正要拆的是：这些词分别在回答搭建方式、天气能力、容量人数、场景还是价格。</p>
  </section>
  <section class="section" id="c8">
    <h2>08 营销话术与活动标签</h2>
    <div class="chart-panel"><div class="chart-title">活动标签覆盖率 · 热区标签</div>{activity_chart}</div>
    {diag_activity}
    {html_table(["活动/话术", "出现商品数", "覆盖率", "样本销量合计", "样例活动信息"], [[r["term"], r["count"], r["coverage"], num(r["sales_sum"]), r["sample_activity"][:44]] for r in analysis["activities"]])}
  </section>
  <section class="section" id="c9">
    <h2>09 头部爆款 TOP10</h2>
    {html_table(["排名", "商品类型", "价格", "销量文本", "店铺", "所在地", "标题"], [[r["rank"], r["type"], money(r["price"]), r["sales_text"], r["shop"], r["location"], r["title"][:44]] for r in analysis["top_items"]])}
    <p>TOP10 的价值不是让你照抄，而是判断头部商品把搜索页第一眼押在了什么问题上。</p>
  </section>
  <section class="section" id="c10">
    <h2>10 选中竞品快拆</h2>
    <div class="competitor">
      <p><strong>样本内销量靠前商品：</strong>{html.escape(str(top.get("title", "缺失")))}</p>
      <p><strong>店铺/价格/销量：</strong>{html.escape(str(top.get("shop", "缺失")))} / {money(top.get("price"))} 元 / {html.escape(str(top.get("sales_text", "缺失")))}</p>
      <p><strong>商品类型：</strong>{html.escape(str(top.get("type", "缺失")))}</p>
      <p><strong>标签/规格线索：</strong>{html.escape(str(top.get("tags", "") or "缺失"))}</p>
      <p><strong>活动信息：</strong>{html.escape(str(top.get("activity", "") or "缺失"))}</p>
    </div>
    <p class="note">当前输入只能支持搜索结果页快拆。要做完整竞品报告，需要继续补充详情页图片、评价、问大家和 SKU 图。</p>
  </section>
  <section class="section" id="c11">
    <h2>11 机会点与风险提示</h2>
    <div class="grid2">{opportunity_html}{risk_html}</div>
  </section>
  <section class="section" id="c12">
    <h2>12 第一轮经营动作</h2>
    <div class="grid2">{action_html}</div>
  </section>
  <section class="section">
    <h2>13 下一步补数清单</h2>
    <ul>
      <li>完整竞品拆解：补 TOP3 商品详情页图片、SKU图、主图视频、评价和问大家。</li>
      <li>主图优化：用 TOP10 商品主图链接接主图洞察 Skill，继续拆视觉标签矩阵和点击缺口。</li>
      <li>自家链接方案：补自家商品成本、SKU、当前主图、详情页和评价反馈，再生成标题/主图/SKU测试 Brief。</li>
    </ul>
  </section>
  <section class="section boundary">
    <h2>14 数据边界</h2>
    <ul>{boundary_html}</ul>
  </section>
</main>
</body>
</html>
"""

def write_outputs(products: list[Product], analysis: dict, output_dir: Path) -> Path:
    formal = output_dir / FORMAL_DIR
    formal.mkdir(parents=True, exist_ok=True)

    product_rows = [product_public(p) for p in products]
    write_csv(
        formal / "商品样本清单.csv",
        product_rows,
        ["item_id", "title", "price", "sales_text", "sales_value", "tags", "activity", "shop", "is_tmall", "location", "image_url", "item_url", "source_file"],
    )
    write_csv(
        formal / "词根与卖点矩阵.csv",
        analysis["terms"],
        ["term", "count", "coverage", "sales_sum", "avg_sales", "avg_price", "sample_title"],
    )
    write_csv(
        formal / "市场结构扫描.csv",
        analysis["product_types"],
        ["type", "count", "share", "sales_sum", "avg_sales", "median_price", "sample_title"],
    )
    write_csv(
        formal / "活动标签矩阵.csv",
        analysis["activities"],
        ["term", "count", "coverage", "sales_sum", "sample_activity"],
    )
    write_csv(
        formal / "头部爆款TOP10.csv",
        analysis["top_items"],
        ["rank", "type", "price", "sales_text", "sales_value", "shop", "location", "title", "tags", "activity", "image_url", "item_url"],
    )
    band_shop_rows = []
    for row in analysis["price_bands"]:
        band_shop_rows.append({"type": "price_band", **row})
    for row in analysis["top_shops"]:
        band_shop_rows.append({"type": "shop", **row})
    write_csv(
        formal / "价格带与店铺格局.csv",
        band_shop_rows,
        ["type", "band", "range", "name", "count", "share", "sales_sum", "avg_sales", "sample_title"],
    )
    (formal / "market_insight.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (formal / "搜索结果页竞品洞察报告.md").write_text(build_markdown(analysis), encoding="utf-8")
    (formal / "搜索结果页竞品洞察报告.html").write_text(build_html(analysis), encoding="utf-8")
    return formal

def collect_input_files(args: argparse.Namespace) -> list[Path]:
    paths: list[Path] = []
    if args.input_files:
        paths.extend(Path(p) for p in args.input_files)
    if args.input_dir:
        root = Path(args.input_dir)
        paths.extend(sorted(root.glob("*.xlsx")))
        paths.extend(sorted(root.glob("*.csv")))
    unique = []
    seen = set()
    for path in paths:
        resolved = path.resolve()
        if resolved.exists() and resolved not in seen:
            unique.append(resolved)
            seen.add(resolved)
    return unique

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate ecommerce search-result competitor insight report.")
    parser.add_argument("--input-files", nargs="*", help="One or more xlsx/csv exports.")
    parser.add_argument("--input-dir", help="Folder containing xlsx/csv exports.")
    parser.add_argument("--keyword", required=True, help="Search keyword or category phrase.")
    parser.add_argument("--category", default="generic", help="Category lexicon name under references/category_lexicons, e.g. tent_outdoor.")
    parser.add_argument("--lexicon-file", help="Custom category lexicon JSON file.")
    parser.add_argument("--output-dir", required=True, help="Output directory.")
    args = parser.parse_args()

    paths = collect_input_files(args)
    if not paths:
        print("No input files found.", file=sys.stderr)
        return 2

    products, stats = load_products(paths)
    if not products:
        print("No product rows parsed.", file=sys.stderr)
        return 3
    if not any(p.title for p in products):
        print("Missing title field. Cannot analyze title roots or selling points.", file=sys.stderr)
        return 4

    lexicon = load_lexicon(args.category, args.lexicon_file)
    analysis = build_analysis(products, stats, args.keyword, lexicon)
    formal = write_outputs(products, analysis, Path(args.output_dir))
    print(f"Generated: {formal}")
    print(f"Raw rows: {stats['raw_rows']} | Unique products: {stats['unique_products']} | Duplicates: {stats['duplicate_rows']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
