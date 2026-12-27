"""Offline checks on independently transcribed source, image and form evidence."""
from decimal import Decimal
import re
from unicodedata import normalize

import matching

WEIGHT = re.compile(r"(?<![0-9.])([0-9]+(?:\.[0-9]+)?|半|一|两|二|三|四|五|六|七|八|九|十)(千克|公斤|克|kg|g|毫升|ml|升|l|斤)(?![a-wyz])")
UNITS = "袋包盒瓶罐个件只套支张条双片台把本卷箱桶杯组枚块份板提对"
PACK = re.compile(r"(?<![0-9.])([0-9]+|单|一|两|二|三|四|五|六|七|八|九|十)([" + UNITS + r"])")
MULT = re.compile(r"(?:[x×*])([0-9]+)(?![0-9.])")
NUM = dict(zip("单一两二三四五六七八九十", [1,1,2,2,3,4,5,6,7,8,9,10]))
SC = re.compile(r"SC\d{14}", re.ASCII)
STANDARD = re.compile(r"(?:GB(?:/T)?|SB/T|DB\d*|Q/|NY/T|T/|LS/T|QB/T|GH/T|HG/T|SN/T|BB/T|GB/Z).*\d.*")


def key(value):
    return re.sub(r"\s+", "", normalize("NFKC", value).casefold())


def weights(text):
    result = set()
    # Keep the space between a model number and an amount (e.g. T45 25kg).
    text = normalize("NFKC", text).casefold()
    text = re.sub(r"(?<=\d)\s+(?=千克|公斤|克|kg|g|毫升|ml|升|l|斤)", "", text)
    for n, unit in WEIGHT.findall(text):
        amount = Decimal("0.5" if n == "半" else NUM.get(n, n))
        if unit in ("千克", "公斤", "kg"):
            result.add((amount * 1000, "g"))
        elif unit in ("升", "l"):
            result.add((amount * 1000, "ml"))
        else:
            result.add((amount, {"克":"g", "毫升":"ml"}.get(unit, unit)))
    return result


def packs(text):
    return {(int(n) if n.isdigit() else NUM[n], u) for n, u in PACK.findall(key(text))}


def package(entry, source):
    name = entry["name"]
    found = packs(name)
    counts = {c for c, u in found} | {int(n) for n in MULT.findall(key(name))}
    units = {u for c, u in found}
    unit = entry.get("unit", source.get("package_unit"))
    count = entry.get("count")
    if unit is not None and (not isinstance(unit, str) or len(unit) != 1 or unit not in UNITS):
        raise ValueError(name + " 包装单位需核实")
    if count is not None and (type(count) is not int or count < 1):
        raise ValueError(name + " 件数无效")
    if count is not None:
        counts.add(count)
    if unit:
        units.add(unit)
    if len(units) > 1 or len(counts) > 1:
        raise ValueError(name + " 多重包装或件数冲突，核实销售单位与内外包装")
    return (next(iter(counts), None), next(iter(units), None))


def check_source(src):
    data = src.get("rows")
    if not isinstance(data, list) or not data:
        raise ValueError("先核实在售 SKU 和单件价格")
    names = [r.get("name") for r in data]
    if any(not isinstance(n, str) or not key(n) for n in names) or len({key(n) for n in names}) != len(names):
        raise ValueError("SKU 名称为空或重复，请用完整组合区分")
    n = src.get("available_sku_count")
    options = src.get("available_skus")
    if type(n) is not int or n != len(data) or options != names:
        raise ValueError("独立盘点的淘宝在售总数、组合原名或顺序与逐款采价记录不符，请再次展开全部选项")
    if not isinstance(src.get("core_name"), str) or not key(src["core_name"]):
        raise ValueError("请从同款商品资料提取适合短标题的核心品名 core_name")
    if src.get("category_kind") not in ("食品", "非食品"):
        raise ValueError("请按当前类目确认 category_kind 为食品或非食品")
    if type(src.get("sku_image_required")) is not bool:
        raise ValueError("核实当前类目是否要求规格图")
    for entry in data:
        package(entry, src)
        if entry.get("price_kind") != ("指定基准" if entry.get("basis") == "逐款指定" else "普通单件"):
            raise ValueError(entry["name"] + " 缺少可复用的单件价格依据，排除会员、新人、红包及多件优惠")
        if entry.get("personal_discount") or entry.get("multi_buy"):
            raise ValueError(entry["name"] + " 需排除个人或多件优惠")
    return data


def price_warnings(data, values):
    # A large spread can be legitimate. Ask for a second read, never change the price.
    low, high = min(values), max(values)
    if high < 4 * low:
        return []
    return [r["name"] + " 规格间价差达到4倍，请重新读取该款单件基准价"
            for r, value in zip(data, values)
            if (high >= value * 4 or value >= low * 4)
            and str(r.get("price_recheck", "")).strip() != str(r["price"]).strip()]


def item_weights(entry):
    stated = weights(entry["name"])
    if entry.get("weight"):
        explicit = weights(entry["weight"])
        if len(explicit) != 1 or (stated and stated != explicit):
            raise ValueError(entry["name"] + " 单件净含量与规格不一致")
        return explicit
    return stated


def common_weight(src):
    values = [item_weights(r) for r in src["rows"]]
    if src.get("common_weight"):
        declared = weights(src["common_weight"])
        if len(declared) != 1 or any(w and w != declared for w in values):
            raise ValueError("共同净含量与各款不符，区分单件与多包装")
        return declared
    if all(v == values[0] for v in values) and len(values[0]) == 1:
        return values[0]
    return set()


def title_issues(short, src, weight_first):
    if not isinstance(short, str) or not short.strip() or sum(1 if ord(c) < 128 else 2 for c in short) > 24:
        return ["导购短标题未读到或估算超长"]
    problems = []
    if key(src["core_name"]) not in key(short):
        problems.append("导购短标题缺少来源核心品名 " + src["core_name"])
    target = common_weight(src)
    seen = weights(short)
    if (seen and seen != target) or (weight_first and target and not seen):
        problems.append("导购短标题净含量缺失、不一致或用一款代表多种重量")
    expected = {package(r, src) for r in src["rows"]}
    if packs(short) - expected or (packs(short) and len(expected) != 1):
        problems.append("导购短标题包装件数或单位与在售组合不一致")
    for n in MULT.findall(key(short)):
        if {count for count, _ in expected} != {int(n)}:
            problems.append("导购短标题出现未核实的倍数或件数")
    return problems


def sku_text(value):
    """Normalize the syntax of an amount, never its magnitude, count, or packaging."""
    text = normalize("NFKC", value).strip()
    units = {"千克": "kg", "公斤": "kg", "克": "g", "毫升": "ml", "升": "l"}
    text = re.sub(r"(\d)\s*(千克|公斤|克|kg|g|毫升|ml|升|l)(?![a-wyz])",
                  lambda m: m[1] + units.get(m[2], m[2].lower()), text, flags=re.I)
    return re.sub(r"\s*[*×xX]\s*(\d+)\s*([" + UNITS + r"])$", r"*\1\2", text)


def structured_name(entry, source):
    """Build a one-piece display only from verified units and the complete item name."""
    name = entry["name"]
    count, unit = package(entry, source)
    if count != 1 or not unit or packs(name) or MULT.search(key(name)):
        return None
    if not weights(name) and entry.get("weight"):
        weight = normalize("NFKC", entry["weight"]).strip()
        if not re.fullmatch(r"(?:[1-9]\d*(?:\.\d+)?|0\.\d*[1-9]\d*)\s*(?:千克|公斤|克|kg|g|毫升|ml|升|l)", weight, re.I):
            raise ValueError("请给出明确的单件净含量和单位 " + name)
        if name[-1].isdigit():
            name += " "
        name += weight
    return name + "*1" + unit


def structured_ok(display, entry, source):
    target = structured_name(entry, source)
    return bool(target and sku_text(display) == sku_text(target))


def layout(entry, src):
    """Only split columns supplied by the operator. Never invent a combination."""
    if "parts" in entry:
        parts = entry["parts"]
        if ("flavour" in entry or not isinstance(parts, list) or len(parts) not in (2, 3)
                or any(not isinstance(p, str) or not p.strip() or p != p.strip() for p in parts)
                or "".join(parts) != entry["name"]):
            raise ValueError("分列需逐项核实，按顺序拼成淘宝原名，不得混用 flavour")
        return parts
    if "flavour" not in entry:
        return None
    name, flavour = entry["name"], entry["flavour"]
    count, unit = package(entry, src)
    if (len(src["rows"]) != 1 or not isinstance(flavour, str)
            or not re.fullmatch(r"[\u4e00-\u9fffA-Za-z]{1,12}", flavour)
            or not name.startswith(flavour) or count != 1 or not unit):
        raise ValueError("只可拆分已核实单件原名的口味前缀")
    primary = (structured_name(entry, src) or name)[len(flavour):]
    match = re.fullmatch(r"(.+?)(\d+(?:\.\d+)?(?:kg|g|ml|l))\*1" + unit, sku_text(primary))
    if (not match or not match[1].strip() or flavour in match[1] or weights(match[1])
            or packs(match[1]) or MULT.search(key(match[1])) or weights(match[2]) != item_weights(entry)):
        raise ValueError("拆分后应完整保留品名、净含量和单件包装")
    return [primary, flavour]


def row_matches(seen, entry, src):
    display = seen.get("name")
    if not isinstance(display, str):
        return False
    columns = layout(entry, src)
    parts = seen.get("parts")
    if columns is not None:
        if (not isinstance(parts, list) or len(columns) != len(parts)
                or any(not isinstance(p, str) or not p.strip() for p in parts)
                or "".join(parts) != display):
            return False
        if "flavour" in entry:
            return parts[1] == columns[1] and sku_text(parts[0]) == sku_text(columns[0])
        return all(sku_text(p) == sku_text(w) for p, w in zip(parts, columns))
    if parts is not None or seen.get("split"):
        return False
    return (sku_text(display) == sku_text(entry["name"])
            or (seen.get("structured") is True and structured_ok(display, entry, src)))


def photo_check(entry, picture, source, labels):
    name = entry["name"]
    evidence = entry.get("image_evidence")
    if not isinstance(evidence, str) or not evidence.strip():
        raise ValueError(name + " 需读取规格图可见内容并与对应款核对")
    label = picture["label"]
    if key(label) != key(name) and key(name) in labels:
        raise ValueError(name + " 已有同名规格图，手工指定了另一张")
    own = item_weights(entry) or common_weight(source)
    pack = package(entry, source)
    for fragment in (label, evidence):
        if any(int(n) != pack[0] for n in MULT.findall(key(fragment))):
            raise ValueError(name + " 图片标注倍数与销售件数不符")
        if own and weights(fragment) - own:
            raise ValueError(name + " 图片或文件名净含量不符")
        if any((pack[0] and n != pack[0]) or (pack[1] and u != pack[1]) for n, u in packs(fragment)):
            raise ValueError(name + " 图片包装与该款不符")
        if key(fragment) != key(name) and any(key(fragment) == key(n) for n in source["available_skus"]):
            raise ValueError(name + " 图片明确对应其他在售规格")


def attributes(src, form=None):
    """Check only fields shown for this category. Missing evidence stays pending."""
    expected = src.get("attributes", {})
    required = src.get("required_attributes", [])
    if (not isinstance(expected, dict) or not isinstance(required, list)
            or any(not isinstance(k, str) or not k.strip() for k in required)):
        raise ValueError("动态属性或必填清单格式不符")
    pending = []
    errors = []
    seen = {} if form is None else form.get("attributes", {})
    if not isinstance(seen, dict):
        raise ValueError("请读取表单属性")
    wanted = set(required)
    chosen = matching.choose_brand(src)
    if form is not None:
        if chosen and form.get("brand_id") != chosen:
            errors.append("品牌编号未实读或与已核准选项不符")
        new = form.get("required_attributes", [])
        if not isinstance(new, list) or any(not isinstance(k, str) or not k.strip() for k in new):
            raise ValueError("请重新读取本次必填项")
        for field in sorted(set(new) - wanted - set(expected)):
            errors.append("联动后新增必填项，请核实 " + field)
        wanted.update(new)
        if src.get("category_path") and src["category_path"] != form.get("category_path"):
            errors.append("类目已变化或未读回，须重新核对属性和规格")
    if src["category_kind"] == "食品":
        origin = matching.origin_type(expected.get("产地类型"))
        for item in (expected, seen):
            kind = matching.origin_type(item.get("产地与包装"))
            if kind and origin and kind != origin:
                errors.append("产地与包装和产地类型矛盾，请按标签核实")
        wanted.add("产地类型")
        if origin == "国产":
            wanted.update(("产品标准代号", "生产许可证编号"))
        elif origin != "进口":
            pending.append("食品产地类型需按包装确认国产、进口或分装情况")
        if "多口味共用" in expected and type(expected["多口味共用"]) is not bool:
            errors.append("请核对多口味共用勾选状态")
        if expected.get("多口味共用") is False and expected.get("对应规格"):
            errors.append("未共用标签时不能保留对应规格")
        if expected.get("多口味共用") is True:
            if expected.get("对应规格") not in src["available_skus"]:
                pending.append("多口味食品资料需注明对应在售规格")
        for record in ([expected, seen] if form is not None else [expected]):
            standard = key(str(record.get("产品标准代号") or "")).upper()
            license_no = key(str(record.get("生产许可证编号") or "")).upper()
            if standard.startswith("GB") and not re.fullmatch(
                    r"GB(?:/T|/Z)?[1-9]\d*(?:\.\d+)*(?:[-—–]\d{4})?", standard):
                errors.append("请核实完整产品标准代号，不能填写占位值")
            if standard.startswith("SC") or (license_no and not SC.fullmatch(license_no)):
                errors.append("产品标准代号与生产许可证编号混填或 SC 编号格式有误")
            if standard and not standard.startswith("SC") and not STANDARD.fullmatch(standard):
                pending.append("产品标准代号格式待核实，请查看对应包装")
    for field in sorted(wanted | set(expected)):
        value = expected.get(field)
        missing = value is None or (isinstance(value, str) and value.strip() in ("", "详见包装", "详情见包装", "未知"))
        if missing:
            if field in wanted:
                pending.append(field + " 缺少商品依据")
            if form is not None and seen.get(field) not in (None, ""):
                errors.append(field + " 没有来源依据，核对自动识别值")
        elif form is not None and not matching.equivalent(field, value, seen.get(field)):
            errors.append(field + " 与同款来源不符")
    if form is not None:
        extra = [k for k, v in seen.items() if k not in expected and v not in (None, "")]
        if extra:
            errors.append("新增属性需核实来源 " + "、".join(extra))
    return list(dict.fromkeys(pending)), list(dict.fromkeys(errors))
