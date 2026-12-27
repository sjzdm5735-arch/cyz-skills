"""Pure matching rules for visible values. Inputs are scoped to the current product."""
import re
from unicodedata import normalize


def brand_key(value):
    name = normalize("NFKC", value).strip().casefold()
    tokens = re.split(r"\s*/\s*|\s+", name)
    if len(tokens) == 2:
        for zh, en in (tokens, tokens[::-1]):
            if re.fullmatch(r"[\u4e00-\u9fff]+", zh) and re.fullmatch(r"[a-z][a-z0-9.-]*", en):
                return zh + "/" + en
    return re.sub(r"\s*/\s*", "/", " ".join(name.split()))


def choose_brand(src):
    """Same text is insufficient to distinguish two different brand records."""
    name = src.get("attributes", {}).get("品牌")
    chosen = src.get("brand_id")
    options = src.get("brand_options")
    if options is None and chosen is None:
        return None
    if not isinstance(name, str) or not name.strip():
        raise ValueError("先核对同款品牌全名")
    if chosen is not None and (not isinstance(chosen, str) or not re.fullmatch(r"[0-9]+", chosen)):
        raise ValueError("品牌编号应为用户确认的数字字符串")
    if options is None:
        return chosen
    if not isinstance(options, list):
        raise ValueError("品牌候选必须是本次页面选项列表")
    for option in options:
        if (not isinstance(option, dict) or not isinstance(option.get("name"), str)
                or not option["name"].strip()):
            raise ValueError("请完整读取每个候选品牌")
        ident = option.get("id")
        if ident is not None and (not isinstance(ident, str) or not re.fullmatch(r"[0-9]+", ident)):
            raise ValueError("请核实品牌选项编号并使用数字字符串")
    matches = [x for x in options if brand_key(name) == brand_key(x["name"])]
    if not matches:
        raise ValueError("当前没有完整匹配的品牌，不能用近似名称或无品牌代替")
    ids = [x.get("id") for x in matches]
    if chosen is None and len(matches) > 1:
        raise ValueError("同名品牌需确认编号 " + "、".join(str(v or "未读到") for v in ids))
    if chosen is not None and ids.count(chosen) != 1:
        raise ValueError("本次指定的品牌编号未在同名选项中唯一出现")
    result = chosen or ids[0]
    if result and sum(x.get("id") == result for x in options) != 1:
        raise ValueError("品牌编号重复，请重新读取页面")
    return result


# Only use exact, unambiguous pairs. Processing country and distributor address are not synonyms.
COUNTRIES = {
    "法兰西共和国": "法国", "德意志联邦共和国": "德国", "意大利共和国": "意大利",
    "比利时王国": "比利时", "澳大利亚联邦": "澳大利亚", "荷兰王国": "荷兰",
    "美利坚合众国": "美国", "西班牙王国": "西班牙",
}


def origin_type(value):
    if not isinstance(value, str):
        return None
    if value in ("进口", "进口食品"):
        return "进口"
    if value in ("国产", "国产食品", "国产-预包装食品", "国产-散装食品"):
        return "国产"
    return None


def equivalent(field, expected, seen):
    if type(expected) is not type(seen):
        return False
    if expected == seen:
        return True
    if not isinstance(expected, str):
        return False
    if field == "品牌":
        return brand_key(expected) == brand_key(seen)
    if field == "产地":
        return COUNTRIES.get(expected, expected) == COUNTRIES.get(seen, seen)
    if field == "产地类型":
        return ({expected, seen} == {"进口", "进口食品"}
                or {expected, seen} == {"国产", "国产食品"})
    return False


def changes(src, form):
    """Differences for the assistant to resolve individually, never edits or an approval."""
    expected, current = src.get("attributes", {}), form.get("attributes", {})
    fields = set(expected) | set(current) | set(form.get("required_attributes", []))
    result = []
    for field in sorted(fields):
        want, seen = expected.get(field), current.get(field)
        if equivalent(field, want, seen) and not (
                field in form.get("required_attributes", []) and want is None):
            continue
        note = "回查本款资料，确认后改该项并重新读取"
        if want in (None, "", "未知", "详见包装", "详情见包装"):
            note = "缺少依据，核实后处理，不自动覆盖"
        elif field == "生产企业地址":
            note = "区分生产企业与经销商地址，勿整批替换"
        elif field == "贮存条件":
            note = "对照包装核对温度、湿度和单位"
        elif field in ("品牌", "产地", "产地与包装"):
            note = "核对完整选项，变更后重读联动字段"
        elif field == "多口味共用":
            note = "按本次在售口味和包装核实标签适用范围"
        result.append({"field": field, "seen": seen, "expected": want, "review": note})
    return result
