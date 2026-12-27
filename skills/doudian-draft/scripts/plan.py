"""Offline image inventory, draft plan, independent form and saved-draft comparison."""
import argparse
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from unicodedata import normalize
from urllib.parse import parse_qs, urlsplit

import checks
import matching
import pictures
from checks import key
import settings
from settings import price as calculate, verify_shops
from state import digest

try:
    from PIL import Image
except ImportError:
    Image = None

SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".avif", ".heic", ".jfif", ".tiff"}
GROUPS = {"main": ("1比1主图", "主图", "商品主图", "主图1比1", "1x1主图", "首图", "main"),
          "detail": ("详情图", "详情图_完整版", "详情", "商品详情", "宝贝详情", "详情页", "详情页图", "商品详情图", "detail"),
          "sku": ("SKU图", "SKU", "SKU图片", "规格图", "规格图片", "颜色分类", "颜色图", "销售属性图")}
PREFIX = "|".join(sorted((re.escape(n) for ns in [*GROUPS.values(), ("优化版",)] for n in ns), key=len, reverse=True))
LABEL = re.compile(r"^(?:(?:" + PREFIX + r"))?[_\-\s]*(\d+)(?:[_\-\s]+(.*))?$", re.I)

# Visually verified standalone Taobao price notice. Do not infer from dimensions,
# directory positions alone, or price keywords on an actual product photograph.
PRICE_NOTICE = "f4723aebfea62256ba9b0dcbcf159421b97e8590df61c23f95a52694253034d7"


def as_id(url):
    u = urlsplit(url.strip().replace(r"\&", "&").replace("&amp;", "&"))
    ids = parse_qs(u.query).get("id", [])
    if (u.scheme not in ("https", "http") or u.hostname not in {"item.taobao.com", "detail.tmall.com"}
            or len(ids) != 1 or not re.fullmatch(r"[0-9]+", ids[0])):
        raise ValueError("需要淘宝单品链接。短链接先在浏览器核实最终商品页")
    return ids[0]


def amount(value):
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", text) or Decimal(text) <= 0:
        raise ValueError("需要明确的正数单价，不能使用空值、优惠提示或价格区间")
    return Decimal(text)


def read_json(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    if not isinstance(value, dict):
        raise ValueError("输入需为 JSON 对象")
    return value


def original_set(candidates):
    """Prefer exactly one complete original 1:1 set over derivative assets."""
    originals, derivatives = [], []
    for path in candidates:
        stem = normalize("NFKC", path.stem)
        hit = re.fullmatch(r"(?:(1比1主图|主图1比1|1x1主图|商品主图|主图)[ _-]*)?0?([1-5])", stem, re.I)
        if hit:
            originals.append(((hit[1] or "").lower(), int(hit[2])))
        elif re.fullmatch(r"优化版[ _-]*0?[1-5]|白底图(?:[ _-]*\d+)?", stem):
            derivatives.append(path.name)
        else:
            return []
    if len({prefix for prefix, _ in originals}) == 1 and sorted(n for _, n in originals) == [1, 2, 3, 4, 5]:
        return sorted(derivatives)
    return []


def inventory(folder, issues, src=None, dirs=None, *, skipped=None, notice=None, keep=False, variants=None):
    groups = {}
    src, dirs = src or {}, dirs or {}
    if set(dirs) - set(GROUPS):
        raise ValueError("目录映射请只指定 main、detail、sku 对应的直接子目录名")
    choices = [d for d in folder.iterdir() if d.is_dir() and not d.is_symlink()
               and d.resolve().parent == folder and d.resolve() == d]
    assigned = set()
    if skipped is None:
        skipped = []
    if notice and not re.fullmatch(r"[a-f0-9]{64}", notice):
        raise ValueError("请用已目视核实的末张淘宝价格说明图 SHA256")
    for kind, aliases in GROUPS.items():
        label = aliases[0]
        matches = [d for d in choices if key(d.name) in {key(a) for a in aliases}]
        order, excluded = [], []
        if kind in dirs:
            choice = dirs[kind]
            if isinstance(choice, dict):
                order = choice.get("order", [])
                excluded = choice.get("confirmed_exclusions", [])
                choice = choice.get("folder")
                if (not isinstance(order, list) or not order or not isinstance(excluded, list)
                        or not all(isinstance(n, str) for n in order + excluded)
                        or len(set(order + excluded)) != len(order + excluded)):
                    raise ValueError("手工排序需要无重复的准确文件名及经确认的排除清单")
            if not isinstance(choice, str) or not choice:
                raise ValueError("需指定目录名")
            matches = [d for d in choices if d.name == choice]
        optional = kind == "sku" and (not src or src.get("sku_image_required") is False)
        rows = groups[kind] = []
        if not matches and optional and kind not in dirs:
            continue
        if len(matches) != 1:
            issues.append("请定位唯一目录 " + label + " " + "、".join(d.name for d in matches))
            continue
        base = matches[0]
        if base in assigned:
            raise ValueError("不同用途不能指定同一目录")
        assigned.add(base)
        candidates = [p for p in base.iterdir() if p.suffix.lower() in SUFFIXES and p.is_file()]
        if kind == "main" and not order:
            excluded = original_set(candidates)
            optimized = [p for p in candidates if normalize("NFKC", p.stem).startswith("优化版")]
            if not excluded and 0 < len(optimized) < len(candidates):
                issues.append("原主图与优化版混放，未找到唯一完整原图，请确认采用哪一组")
            if variants is not None:
                variants.extend(excluded)
        if order and set(order + excluded) != {p.name for p in candidates}:
            raise ValueError(label + " 手工排序未覆盖全部本地素材或含不存在文件")
        for p in candidates:
            if p.name in excluded:
                continue
            if p.is_symlink() or p.resolve().parent != base.resolve():
                issues.append("跳过外部链接 " + p.name)
                continue
            match = LABEL.fullmatch(normalize("NFKC", p.stem))
            num = order.index(p.name) + 1 if order else (int(match[1]) if match else None)
            if num is None:
                issues.append("请确认文件次序 " + p.name)
            if p.suffix.lower() not in {".jpg", ".jpeg", ".png"} and not order:
                issues.append("核对页面是否接受此格式 " + p.name)
            item = {"n": num, "file": str(p), "label": (match[2] or "") if match else p.stem}
            h = sha256()
            with p.open("rb") as data:
                for chunk in iter(lambda: data.read(1024 * 1024), b""):
                    h.update(chunk)
            item["sha256"] = h.hexdigest()
            if not p.stat().st_size:
                issues.append("空图片 " + p.name)
            if Image:
                try:
                    with Image.open(p) as img:
                        item["size"] = list(img.size)
                        img.verify()
                except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
                    issues.append("图片不可读 " + p.name)
            rows.append(item)
        rows.sort(key=lambda f: (f["n"] is None, f["n"] or 0, key(f["file"])))
        numbers = [f["n"] for f in rows if f["n"] is not None]
        if len(numbers) != len(set(numbers)):
            issues.append(label + " 存在重复编号")
        if numbers and numbers != list(range(1, len(numbers) + 1)):
            issues.append(label + " 序号不连续，请确认是否缺图")
        if kind == "detail" and not keep:
            # Decide once on the original last image, before checking the count.
            ordered = (rows and not excluded and len(rows) == len(candidates)
                       and numbers == list(range(1, len(rows) + 1)))
            if notice and (not ordered or rows[-1]["sha256"] != notice):
                raise ValueError("目视确认的价格说明与实际详情末图不符或排序不明，已停止排除")
            if ordered and rows[-1]["sha256"] == (notice or PRICE_NOTICE):
                tail = rows.pop()
                skipped.append(dict(group="detail", n=tail["n"], name=Path(tail["file"]).name,
                                    sha256=tail["sha256"], reason="末张独立淘宝价格说明"))
                if not rows:
                    issues.append("去掉淘宝价格说明后没有商品详情图，请补充详情素材")
        if not rows and not optional:
            issues.append(label + " 未找到图片")
        if kind in ("main", "detail"):
            minimum = src.get(kind + "_min", 1)
            maximum = src.get(kind + "_max", 5 if kind == "main" else 50)
            if type(minimum) is not int or type(maximum) is not int or not (0 <= minimum <= maximum):
                raise ValueError("请核对页面图片限制")
            if not minimum <= len(rows) <= maximum:
                issues.append(f"{label} 共{len(rows)}张，请核实页面要求 {minimum}~{maximum} 张，未截取")
    if notice and not skipped:
        raise ValueError("没有找到对应的末张淘宝价格说明")
    return groups


def make_rows(src, item_id, files, config, stocks=None):
    if str(src.get("item_id")) != item_id:
        raise ValueError("淘宝商品 ID 与链接不符")
    data = checks.check_source(src)
    checks.common_weight(src)
    stocks = stocks or {}
    if set(stocks) - set(src["available_skus"]):
        raise ValueError("临时库存含非在售组合，请核对规格")
    planned, used = [], set()
    labels = {key(f["label"]) for f in files}
    for entry in data:
        name = entry["name"]
        if entry.get("basis") != config["basis"] and not (
            entry.get("basis") == "单件价" and config["basis"] != "逐款指定"
            and entry.get("only_price") is True
        ):
            raise ValueError(name + " 取价口径与用户规则不匹配")
        base = amount(entry.get("price"))
        final = calculate(base, config)
        stock = stocks.get(name, config["stock"])
        if "stock" in entry and entry["stock"] != stock:
            raise ValueError(name + " 库存与计划不一致，使用 --override 指定本次库存")
        code = ""
        if config["merchant_code"] == "逐款指定":
            code = entry.get("merchant_code")
            if not isinstance(code, str) or not code.strip():
                raise ValueError(name + " 缺少用户指定的商家编码")
        photo = None
        if not files and not src["sku_image_required"] and not entry.get("image"):
            pass
        else:
            if "image" in entry:
                candidates = [f for f in files if Path(f["file"]).name == entry["image"]]
            else:
                candidates = [f for f in files if key(f["label"]) == key(name)]
            if len(candidates) != 1:
                raise ValueError(name + " 无唯一规格图，请目视核对后在 image 给出准确文件名")
            pic = candidates[0]
            photo = Path(pic["file"]).name
            if photo in used and entry.get("shared_verified") is not True:
                raise ValueError(name + " 与其他规格共用图片，请核实")
            checks.photo_check(entry, pic, src, labels)
            used.add(photo)
        planned.append(dict(name=name, basis=entry["basis"], source_price=str(base),
                            price=str(final), stock=stock, merchant_code=code, image=photo))
        parts = checks.layout(entry, src)
        if parts:
            planned[-1]["parts"] = parts
        else:
            display = checks.structured_name(entry, src)
            if display:
                planned[-1]["structured_name"] = display
    if len({len(r.get("parts", [r["name"]])) for r in planned}) != 1:
        raise ValueError("各行的规格列数不一致")
    groups = {}
    for row in planned:
        if "parts" in row and row["image"]:
            primary = checks.sku_text(row["parts"][0])
            if groups.setdefault(primary, row["image"]) != row["image"]:
                raise ValueError("同一主规格绑定多张规格图，请核实图片维度")
    return planned


def compare(plan, actual, src, config):
    problems = []
    def check(ok, message):
        if not ok:
            problems.append(message)
    verify_shops(config, actual)
    check(actual.get("title") == plan["title"], "商品标题不符")
    problems.extend(checks.title_issues(actual.get("short_title"), src, config["weight_first"]))
    pending, errors = checks.attributes(src, actual)
    problems.extend(errors)
    check(actual.get("mode") == "现货", "未核实现货模式")
    for field in ("dispatch", "stock_rule", "freight", "after_sale"):
        expected = config[field]
        if field == "after_sale" and expected == "沿用页面":
            check(actual.get("after_sale_unchanged") is True, "请核对售后设置未变更")
        else:
            check(actual.get(field) == expected, "未核实或不符 " + expected)
    for tag in ("main", "detail"):
        check(pictures.in_order(actual.get(tag), [f["n"] for f in plan["files"][tag]]),
              tag + " 图数量或顺序不符")
    rows = actual.get("rows")
    if not isinstance(rows, list):
        raise ValueError("缺少抖店表格实读值 rows")
    check(len(rows) == len(plan["rows"]), "在售组合数不符")
    for idx, (want, seen) in enumerate(zip(plan["rows"], rows), 1):
        prefix = f"第{idx}行 "
        matched = [i for i, row in enumerate(src["rows"], 1) if checks.row_matches(seen, row, src)]
        exact = matched == [idx]
        check(exact, prefix + "规格名称、件数、单位或顺序不符")
        check(seen.get("enabled") is True or seen.get("enabled") == "无开关", prefix + "组合未启用或未核实")
        try:
            check(amount(seen.get("price")) == Decimal(want["price"]), prefix + f"价格不符，计划 {want['price']}，实读 {seen.get('price')}")
        except ValueError:
            problems.append(prefix + "价格缺失或无效")
        check(str(seen.get("stock")) == str(want["stock"]), prefix + f"库存不符，计划 {want['stock']}，实读 {seen.get('stock')}")
        check(seen.get("merchant_code") == want["merchant_code"], prefix + "商家编码不符")
        check("image" in seen and seen["image"] == want["image"], prefix + "预览图不符")
    return problems, pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="从淘宝所见整理的价格和组合 JSON")
    parser.add_argument("--observed", type=Path, help="抖店表单逐项实读 JSON")
    parser.add_argument("--out", type=Path, help="可选，写入新的本地 JSON 文件，禁止覆盖")
    parser.add_argument("--preset", help="本次选用的具名经营规则")
    tail = parser.add_mutually_exclusive_group()
    tail.add_argument("--taobao-price-tail", type=str.lower, metavar="SHA256",
                      help="人工核实新版淘宝价格说明专页后绑定末图摘要")
    tail.add_argument("--keep-price-tail", action="store_true", help="用户本次明确要保留淘宝价格说明")
    parser.add_argument("--preview", type=Path, help="只在本地生成编号预览，指定新 JPG 路径")
    parser.add_argument("--cards", type=Path, help="当前新建页各分区实读的图片编号或文件名")
    for name in ("override", "dirs", "baseline"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if (args.preset or args.override) and not args.source:
        parser.error("选择规则需要 --source")
    if args.observed and not args.source:
        parser.error("--observed 需要 --source")
    folder = args.folder.resolve(strict=True)
    if not folder.is_dir():
        raise ValueError("需要商品文件夹")
    issues = []
    units = sum(1 if ord(c) < 128 else 2 for c in folder.name)
    src = read_json(args.source) if args.source else None
    initial = read_json(args.baseline) if args.baseline else None
    notice, keep = args.taobao_price_tail, args.keep_price_tail
    if notice == "":
        raise ValueError("末图摘要不可为空")
    if initial is not None:
        if notice or keep:
            raise ValueError("已使用基线，不能中途改变尾图决定。请先复核初次清单")
        # Existing tasks keep their original policy, including pre-1.2 drafts.
        prior = initial.get("skipped", [])
        notice = prior[0]["sha256"] if prior else None
        keep = not prior
    skipped = []
    variants = []
    dirs = read_json(args.dirs) if args.dirs else {}
    files = inventory(folder, issues, src, dirs,
                      skipped=skipped, notice=notice, keep=keep, variants=variants)
    plan = {"item_id": as_id(args.url), "title": folder.name, "estimated_units": units,
            "counts": {k: len(v) for k, v in files.items()}, "files": files, "review": issues}
    plan["skipped"] = skipped
    plan["alternate_main"] = variants
    plan["material_key"] = digest([files, skipped, variants] if variants else
                                  [files, skipped] if skipped else files)
    manual_detail = dirs.get("detail")
    exclusions = isinstance(manual_detail, dict) and manual_detail.get("confirmed_exclusions")
    if initial is None and not skipped and not keep and files["detail"] and not exclusions:
        plan["inspect_tail"] = {k: files["detail"][-1][k] for k in ("file", "n", "sha256")}
    plan["orders"] = {tag: [f["n"] for f in files[tag]] for tag in ("main", "detail")}
    if initial is not None:
        if (initial.get("item_id") != plan["item_id"] or initial.get("files") != files
                or initial.get("alternate_main", []) != variants
                or initial.get("skipped", []) != skipped or initial.get("material_key") != plan["material_key"]):
            raise ValueError("素材或商品已变动，与初次盘点不一致，请重新核实")
    if args.preview:
        plan["preview"] = pictures.overview(files, folder, args.preview)
    if args.cards:
        if not initial or args.observed:
            raise ValueError("分区核图需指定 --baseline，不能替代表单实读")
        plan["reconcile"] = pictures.reconcile(files, read_json(args.cards))
        for group, state in plan["reconcile"].items():
            if not state["ready"]:
                issues.append(group + " 尚有缺图或错序，按 reconcile 处理后重新读取")
    if args.source:
        original, version = settings.snapshot(settings.DEFAULT_FILE, observed=src)
        config, stocks = settings.resolve_rules(original, args.preset,
                                                read_json(args.override) if args.override else None)
        verify_shops(config, src)
        if config["title_source"] == "淘宝标题":
            tb_title = src.get("taobao_title")
            if not isinstance(tb_title, str) or not tb_title.strip():
                raise ValueError("请读取本次淘宝完整标题")
            plan["title"] = tb_title
        if "confirmed_title" in src:
            plan["title"] = settings.text(src["confirmed_title"], "经用户确认的标题")
        plan["estimated_units"] = sum(1 if ord(c) < 128 else 2 for c in plan["title"])
        if plan["estimated_units"] > 60:
            issues.append("所选标题估算超长，需确认缩短方式")
        plan["rows"] = make_rows(src, plan["item_id"], files["sku"], config, stocks)
        brand_id = matching.choose_brand(src)
        if brand_id:
            plan["brand_id"] = brand_id
        plan["revision"] = version
        plan["preset"] = args.preset or "默认"
        plan["binding"] = {k: config[k] for k in settings.BINDING}
        plan["pending"], invalid = checks.attributes(src)
        issues.extend(invalid)
        issues.extend(checks.price_warnings(src["rows"], [Decimal(r["source_price"]) for r in plan["rows"]]))
        plan["source_count"] = src["available_sku_count"]
        plan["fingerprint"] = digest([src, files, config, stocks, version, plan["title"]])
        plan["fulfilment"] = {f: config[f] for f in ("dispatch", "stock_rule", "freight", "after_sale")}
        used = {r["image"] for r in plan["rows"]}
        for pic in files["sku"]:
            if (Path(pic["file"]).name not in used
                    and Path(pic["file"]).name not in src.get("verified_unused", [])):
                issues.append("比对未匹配的素材，不能由图片增售 " + Path(pic["file"]).name)
    if args.observed:
        actual = read_json(args.observed)
        plan["differences"], plan["pending"] = compare(plan, actual, src, config)
        plan["corrections"] = matching.changes(src, actual)
        plan["observed"] = {"short_title": actual.get("short_title"), "form_count": len(actual["rows"]),
                            "main": actual.get("main"), "detail": actual.get("detail"),
                            "checked_images": sum(bool(r.get("image")) for r in actual["rows"]),
                            "stage": actual.get("stage")}
        plan["observed"]["draft_ref"] = actual.get("draft_ref")
        plan["observed"]["rows"] = [
            {k: str(r[k]) if k in r and r[k] is not None else None
             for k in ("name", "price", "stock", "image", "enabled", "merchant_code")}
            for r in actual["rows"]]
        plan["observed"]["freight"] = actual.get("freight")
    code = 2 if issues or plan.get("differences") else 0
    if args.source:
        plan["check"] = "有差异" if code else ("待补" if plan["pending"] else
                        ("表单核对一致" if args.observed else "计划已生成"))
    if args.out:
        if args.out.suffix.lower() != ".json" or args.out.resolve().is_relative_to(folder):
            raise ValueError("请在商品目录外另存为新 JSON")
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(plan, stream, ensure_ascii=False, indent=2, default=str)
        plan = {k: v for k, v in plan.items() if k != "files"}
    print(json.dumps(plan, ensure_ascii=False, indent=2, default=str))
    return code


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (ValueError, InvalidOperation, OSError, TypeError, AttributeError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        sys.exit(2)
