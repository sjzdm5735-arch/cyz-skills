"""Minimal local receipts. Does not control the browser or click any form button."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from uuid import uuid4

from plan import as_id, read_json
from pictures import in_order
import settings
from state import HOME, commit, digest, read_version


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def check_plan(plan, identity, item, version, record=None):
    require(plan.get("item_id") == item and plan.get("revision") == version, "商品或设置版本已改变")
    settings.verify_shops(identity, plan["binding"])
    require(plan.get("fingerprint") and plan.get("rows"), "需使用本次完整计划文件")
    if record:
        require(record["fingerprint"] == plan["fingerprint"], "来源、图片或规则变动，先比对本次原计划")


def report(data):
    saved = data["summary"]
    checked = data.get("reopened_values")
    actual = checked or saved
    label = "重开实读" if checked else "保存前核对"
    parts = [data["result"] + "，未发布", label]
    for field, title in (("main", "主图"), ("detail", "详情图")):
        order = actual.get(field)
        count = len(order) if isinstance(order, list) else ("未读到" if checked else order)
        parts.append(f"{title} {count}/{len(data['orders'][field])} 张")
    for name in data.get("alternate_main", []):
        parts.append("备选主图未上传 " + name)
    for skip in data.get("skipped", []):
        parts.append("已跳过 " + skip["name"] + "（" + skip["reason"] + "，原文件保留）")
    total = actual.get("form_count", saved["sku"])
    images = actual.get("checked_images", saved["images"])
    parts += [f"淘宝在售 {data['source_count']} 款，抖店 {total} 款，绑定规格图 {images} 款",
              "导购短标题 " + str(actual.get("short_title") or "未核实"),
              "运费模板 " + str(actual.get("freight") or "未核实")]
    for row in actual.get("rows", saved["prices"]):
        parts.append(f"{row['name']}  售价 {row['price']} 元  库存 {row['stock']}")
    parts.extend("待补 " + problem for problem in data.get("pending", []))
    parts.extend("差异 " + problem for problem in data.get("differences", []))
    return "\n".join(parts)


def receipt(record):
    if not record:
        return {"state": "new", "scope": "draft"}
    data = dict(record)
    data.pop("fingerprint", None)
    if data["state"] in ("saved", "reopened", "discrepancy"):
        data["result"] = {"saved": "已保存，尚未重开核对", "reopened": "草稿已重开核对",
                          "discrepancy": "草稿已保存，重开后有差异"}[data["state"]]
        data["report"] = report(data)
    if data["state"] == "saving":
        data["result"] = "保存结果未知，先检查草稿箱，不要再点保存"
    return data


def run(a):
    item = as_id(a.url)
    identity = read_json(a.identity)
    config, version = settings.snapshot(settings.DEFAULT_FILE, observed=identity)
    settings.verify_shops(config, identity)
    # A second profile in the same shop must still see the same item's receipt.
    path = HOME / "tasks" / (digest([config["doudian_shop"], item]) + ".json")
    raw, revision = read_version(path)
    old = json.loads(raw) if raw else None
    if a.action == "status":
        return receipt(old)
    if old:
        require(a.run == old["run"], "已有任务，请查看 status，核对已有草稿并使用原任务编号")
    else:
        require(a.action == "start" and not a.run, "请先检查是否有同款及进入 start")
    state = old["state"] if old else "new"
    plan = read_json(a.plan) if a.plan else None
    if a.action in ("prepared", "saving", "reopened"):
        require(plan is not None, "该步骤需提供 --plan")
        check_plan(plan, config, item, version, None if a.action == "prepared" else old)
    if a.action == "start":
        require(state not in ("saving", "saved", "reopened", "discrepancy"),
                "已有保存尝试或已存稿，核实原草稿，不可再次创建")
        require(a.empty_confirmed, "请先查商品管理与草稿箱，确认无同款")
        require(not old or a.restart_confirmed, "请恢复已有任务。仅在原窗口关闭且核实无同款后确认重开")
        require(plan and plan["item_id"] == item and plan.get("material_key")
                and not plan["review"] and "differences" not in plan, "请使用本款核对完成的图片盘点文件")
        data = dict(run=uuid4().hex, item_id=item, shop=config["doudian_shop"], state="started",
                    scope="draft", material_key=plan["material_key"], orders=plan["orders"], revision=version,
                    skipped=plan.get("skipped", []), alternate_main=plan.get("alternate_main", []))
    else:
        require(version == old["revision"] or a.action == "saved", "设置已变更，请核对原任务")
        data = dict(old)
        if a.action in ("uploaded", "generated"):
            require(state == {"uploaded": "started", "generated": "uploaded"}[a.action], "上传或生成步骤顺序不符")
            require(a.photos, "需要本阶段实际图片序列 --photos")
            photos = read_json(a.photos)
            require(all(in_order(photos.get(tag), seq) for tag, seq in data["orders"].items()),
                    "主图或详情图缺失、错序，请只修复本次新建页面")
            data["state"] = a.action
        elif a.action == "prepared":
            require(state in ("generated", "prepared") and not plan["review"] and "differences" not in plan,
                    "需先核对生成后的图片，再确认计划")
            require(plan["material_key"] == data["material_key"], "图片与首次盘点不符")
            data.update(state="prepared", fingerprint=plan["fingerprint"],
                        source_count=plan["source_count"], pending=plan["pending"])
        elif a.action == "saving":
            require(state == "prepared", "当前阶段不可重复保存，先查草稿箱")
            observed = plan.get("observed", {})
            require(observed.get("stage") == "before_save" and plan.get("differences") == []
                    and not plan["review"], "保存前请重新读取并核对表单")
            require(not plan["pending"] or a.incomplete_allowed, "有资料待补，需确认页面允许留未完成草稿")
            data.update(state="saving", pending=plan["pending"])
            data["summary"] = {"main": len(observed["main"]), "detail": len(observed["detail"]),
                               "sku": observed["form_count"], "images": observed["checked_images"],
                               "short_title": observed["short_title"], "freight": plan["fulfilment"]["freight"],
                               "prices": [{"name": r["name"], "price": r["price"], "stock": r["stock"]}
                                          for r in plan["rows"]]}
        elif a.action == "saved":
            require(state == "saving" and a.evidence, "需保存提示或同款草稿箱记录")
            data.update(state="saved", evidence=a.evidence, draft_ref=a.draft_ref)
        elif a.action == "reopened":
            require(state in ("saved", "discrepancy"), "先核实保存结果")
            seen = plan.get("observed", {})
            require(seen.get("stage") == "reopened" and "differences" in plan, "请从已重开草稿独立读取")
            require(seen.get("draft_ref") and (not data.get("draft_ref") or seen["draft_ref"] == data["draft_ref"]),
                    "草稿标识缺失或不符，先核实同一商品")
            problems = plan["review"] + plan["differences"]
            if seen.get("short_title") != data["summary"]["short_title"]:
                problems.append("重开后短标题已变化")
            data.update(state="discrepancy" if problems else "reopened", differences=problems,
                        draft_ref=seen["draft_ref"], reopened_values=seen)
        else:
            raise ValueError("未知操作")
    data["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    commit(path, data, revision)
    return receipt(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "start", "uploaded", "generated", "prepared", "saving", "saved", "reopened"))
    parser.add_argument("--url", required=True)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--run")
    parser.add_argument("--photos", type=Path)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--draft-ref")
    parser.add_argument("--evidence", choices=("成功提示", "草稿箱"))
    for flag in ("empty-confirmed", "restart-confirmed", "incomplete-allowed"):
        parser.add_argument("--" + flag, action="store_true")
    try:
        result = run(parser.parse_args())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2 if result.get("state") == "discrepancy" else 0
    except (ValueError, TypeError, AttributeError, KeyError, OSError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
