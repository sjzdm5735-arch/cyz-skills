"""First-run and persistent local settings for the Doudian draft skill (Python 3.10+)."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from edition import DEFAULTS
from state import HOME, commit, read_version

SCHEMA = 1
DEFAULT_FILE = HOME / "settings.json"
MARK = "DOUDIAN_PROFILES="
# Fixed program: no CLI parameters, profile names or user values interpolated.
PROGRAM = ("const rows=(await profiles()).map(p=>({id:p.id,name:p.name}));"
           " console.log('DOUDIAN_PROFILES='+JSON.stringify(rows));")
ROUNDING = {
    "四舍五入到元": ("1", ROUND_HALF_UP), "向上取整": ("1", ROUND_CEILING),
    "向下取整": ("1", ROUND_FLOOR), "保留两位": ("0.01", ROUND_HALF_UP)
}
BINDING = ("profile_id", "profile_name", "taobao_shop", "doudian_shop")
RULES = ("basis", "multiplier", "adjustment", "rounding", "stock", "stock_rule",
         "dispatch", "freight", "after_sale", "merchant_code", "title_source", "weight_first")
# Example choices for a first-run conversation. No value is persisted on first read.
SUGGESTIONS = dict(basis="店铺优惠后", multiplier="1.00", adjustment="0",
                   rounding="保留两位", stock=0, stock_rule="付款减库存",
                   dispatch="待选择", freight="待选择", after_sale="沿用页面",
                   merchant_code="留空", title_source="文件夹名", weight_first=True)


def read_json(filename):
    raw = sys.stdin.read() if str(filename) == "-" else Path(filename).read_text(encoding="utf-8-sig")
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError("需要一个 JSON 对象")
    return obj


def text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 180 or any(
        ord(c) < 32 for c in value
    ):
        raise ValueError(f"{label} 需要有效的单行文本")
    return value


def profiles():
    exe = shutil.which("ego-browser")
    if not exe:
        raise ValueError("找不到 ego-browser。请先安装或启动 EGO Lite 并确认命令可用。")
    result = subprocess.run([exe, "nodejs", "-e", PROGRAM], capture_output=True,
                            timeout=30, encoding="utf-8", errors="replace", check=False)
    lines = [s[len(MARK):] for s in result.stdout.splitlines() if s.startswith(MARK)]
    if result.returncode or len(lines) != 1 or "\ufffd" in lines[0]:
        raise ValueError("无法读取 EGO 环境。运行 ego-browser skill 检查当前版本及连接。")
    items = json.loads(lines[0])
    if not isinstance(items, list) or not items:
        raise ValueError("没有可用的 EGO 环境，请先在 EGO 里创建或启用环境。")
    result = [{"id": text(p["id"], "环境 ID"), "name": text(p["name"], "环境名")} for p in items]
    if len({p["id"] for p in result}) != len(result):
        raise ValueError("环境 ID 重复，请重新检查所连接的 EGO 实例。")
    return result


def verify_profile(config, available):
    if not any(p["id"] == config["profile_id"] and p["name"] == config["profile_name"]
               for p in available):
        raise ValueError("已选环境不存在、已改名或 ID 已变，重新让用户选择。不能改用默认环境。")


def verify_shops(config, observed):
    if not isinstance(observed, dict):
        raise ValueError("缺少本次浏览器环境和店铺实读值")
    bad = [f for f in BINDING if observed.get(f) != config[f]]
    if bad:
        raise ValueError("以下信息未核实或不一致，暂停写入：" + "、".join(bad))


def price(value, config):
    adjusted = Decimal(str(value)) * Decimal(config["multiplier"]) + Decimal(config["adjustment"])
    unit, rounding = ROUNDING[config["rounding"]]
    total = adjusted.quantize(Decimal(unit), rounding=rounding)
    if total <= 0:
        raise ValueError("规则计算得到非正售价，请核实取价和规则")
    return total


def validate_base(c):
    if set(c) != set(BINDING + RULES + ("schema",)) or type(c.get("schema")) is not int or c["schema"] != SCHEMA:
        raise ValueError("配置字段或版本不匹配。只使用本技能规定的字段，不保存登录信息。")
    for k in (*BINDING, "dispatch", "freight", "after_sale"):
        if text(c[k], k).strip() in ("待选择", "待填写", "未选择"):
            raise ValueError(f"需要确定 {k}")
    if not re.fullmatch(r"\d{1,6}(?:\.\d{1,6})?", str(c["multiplier"])) or Decimal(str(c["multiplier"])) <= 0:
        raise ValueError("倍率必须是正数，最多六位小数")
    if not re.fullmatch(r"-?\d{1,8}(?:\.\d{1,2})?", str(c["adjustment"])):
        raise ValueError("加减额须为金额，最多两位小数")
    if type(c["stock"]) is not int or c["stock"] < 0:
        raise ValueError("每个规格的库存必须是非负整数")
    if type(c["weight_first"]) is not bool:
        raise ValueError("短标题重量优先须为布尔值")
    for name, options in {
        "basis": ("店铺优惠后", "优惠前", "逐款指定"), "rounding": ROUNDING,
        "stock_rule": ("付款减库存", "下单减库存"),
        "merchant_code": ("留空", "逐款指定"), "title_source": ("文件夹名", "淘宝标题")
    }.items():
        if not isinstance(c[name], str) or c[name] not in options:
            raise ValueError(f"{name} 可选 " + "、".join(options))
    return dict(c, multiplier=str(c["multiplier"]), adjustment=str(c["adjustment"]))


def validate(c):
    if not isinstance(c, dict):
        raise ValueError("配置需要 JSON 对象")
    root = validate_base({k: v for k, v in c.items() if k != "presets"})
    if "presets" in c:
        if not isinstance(c["presets"], dict):
            raise ValueError("presets 需要具名方案")
        presets = {}
        for name, changes in c["presets"].items():
            if text(name, "方案名").strip() != name or name == "默认":
                raise ValueError("方案名不能是默认或带首尾空格")
            if not isinstance(changes, dict) or not changes or set(changes) - set(RULES):
                raise ValueError("方案只允许覆盖经营规则")
            effective = validate_base({**root, **changes})
            presets[name] = {k: effective[k] for k in changes}
        root["presets"] = presets
    if DEFAULTS and any(root[k] != DEFAULTS[k] for k in BINDING if k != "profile_id"):
        raise ValueError("个人版配置不得切换环境和店铺")
    return root


def resolve_rules(config, preset=None, overrides=None):
    rules = dict(config)
    presets = rules.pop("presets", {})
    if preset is not None:
        if preset not in presets:
            raise ValueError("没有该上架方案，请核实名称")
        rules.update(presets[preset])
    changes = {} if overrides is None else dict(overrides)
    stocks = changes.pop("sku_stock", {})
    if not isinstance(stocks, dict) or any(type(n) is not int or n < 0 for n in stocks.values()):
        raise ValueError("单独库存需按完整 SKU 名给非负整数")
    if set(changes) - set(RULES):
        raise ValueError("临时设置只允许经营规则与 sku_stock")
    return validate_base({**rules, **changes}), stocks


def snapshot(file, *, live=None, observed=None):
    raw, revision = read_version(file)
    if raw is not None:
        try:
            current = validate(json.loads(raw))
        except ValueError as exc:
            raise ValueError(f"设置损坏，请先保留原件。版本 {revision}。{exc}") from exc
    elif DEFAULTS is not None:
        if live is not None:
            hits = [p for p in live if p["name"] == DEFAULTS["profile_name"]]
            if len(hits) != 1:
                raise ValueError("个人环境缺失或重名，暂停操作")
            pid = hits[0]["id"]
        else:
            pid = (observed or {}).get("profile_id")
        current = validate(dict(DEFAULTS, profile_id=pid))
    else:
        raise ValueError("尚未配置。请让助手运行首次设置。")
    if live is not None:
        verify_profile(current, live)
    return current, revision


def load_config(file=DEFAULT_FILE):
    return snapshot(file)[0]


def save_config(config, file, *, replace=False, revision=None):
    config = validate(config)
    if replace and (not revision or revision == "new"):
        raise ValueError("替换需提供原版本 --revision")
    if not replace and revision not in (None, "new"):
        raise ValueError("已有设置请确认后使用 --replace")
    return commit(file, config, revision if replace else "new")


def run(args):
    file = DEFAULT_FILE
    rev = getattr(args, "revision", None)
    if args.command == "profiles":
        return {"profiles": profiles()}
    if args.command in ("status", "show"):
        if not file.exists() and DEFAULTS is None:
            if args.command == "show":
                return {"configured": False, "file": str(file), "settings": None, "revision": "new"}
            return {"state": "setup", "profiles": profiles(), "suggestions": SUGGESTIONS,
                    "revision": "new", "schema": SCHEMA, "binding_fields": list(BINDING)}
        live = profiles() if args.command == "status" or not file.exists() else None
        current, version = snapshot(file, live=live)
        return {"state": "ready", "configured": True, "file": str(file), "settings": current,
                "revision": version, "next": "核对本次两家店铺"}
    if args.command == "verify":
        current, version = snapshot(file, live=profiles())
        verify_shops(current, read_json(args.input))
        if rev is not None and rev != version:
            raise ValueError("本次操作期间配置已变更，请重新生成计划")
        return {"matched": True, "revision": version, "scope": "draft"}
    config = validate(read_json(args.input))
    verify_profile(config, profiles())
    if args.command == "preview":
        version = read_version(file)[1]
        if rev is not None and rev != version:
            raise ValueError("原配置已变化，请重新合并修改")
        return {"settings": config, "scope": "draft", "file": str(file), "revision": version}
    if not args.confirm:
        raise ValueError("请先让本人确认配置摘要，再保存")
    version = save_config(config, file, replace=args.replace, revision=rev)
    return {"saved": True, "revision": version, "file": str(file), "scope": "draft"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="command", required=True)
    for name in ("profiles", "status", "show", "preview", "save", "verify"):
        sub = cmds.add_parser(name)
        if name in ("preview", "save", "verify"):
            sub.add_argument("--revision", help="本轮读取的配置版本")
            sub.add_argument("--input", required=True, help="仅含指定配置字段的 JSON 路径，或 - 表示标准输入")
        if name == "save":
            sub.add_argument("--confirm", action="store_true")
            sub.add_argument("--replace", action="store_true")
    try:
        print(json.dumps(run(parser.parse_args()), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8-sig")
    sys.exit(main())
