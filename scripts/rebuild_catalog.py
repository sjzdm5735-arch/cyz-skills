#!/usr/bin/env python3
"""Rebuild skills.json and synchronize the catalog table (with upstream author attribution) in README.md."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "skills"
CATALOG_PATH = ROOT / "skills.json"
UPSTREAM_PATH = ROOT / "UPSTREAM_SOURCES.json"
README_PATH = ROOT / "README.md"

CATEGORY_ORDER = [
    "电商视觉与商品页",
    "电商数据、推广与店铺运营",
    "搜索关键词与买家需求洞察",
    "社媒账号与资料采集整理",
    "深度分析、研究与开源雷达",
    "设计、RPA 自动化与 Skill 工程",
    "视频蒸馏与制作",
]


def parse_frontmatter(skill_md: Path) -> dict[str, str]:
    text = skill_md.read_text(encoding="utf-8-sig")
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    out: dict[str, str] = {}
    if not m:
        return out
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"\'')
            if k in {"name", "description", "category"} and v and v not in {">", ">-", "|", "|-"}:
                out[k] = v
    return out


def load_upstream_lookup() -> dict[str, dict]:
    lookup: dict[str, dict] = {}
    if not UPSTREAM_PATH.exists():
        return lookup
    reg = json.loads(UPSTREAM_PATH.read_text(encoding="utf-8"))
    for src in reg.get("sources", []):
        repo = src["upstream_repo"]
        branch = src.get("branch", "main")
        for m in src.get("mappings", []):
            sub = m.get("upstream_subpath", ".")
            url = f"https://github.com/{repo}" if sub == "." else f"https://github.com/{repo}/tree/{branch}/{sub}"
            lookup[m["skill_name"]] = {
                "upstream_repo": repo,
                "upstream_author": src.get("author", repo.split("/")[0]),
                "upstream_url": url,
                "upstream_subpath": sub,
                "upstream_commit": src.get("synced_commit", ""),
                "license": src.get("license", "MIT"),
            }
    return lookup


def rebuild(repo_name: str, visibility: str) -> dict:
    existing = {}
    if CATALOG_PATH.exists():
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        existing = {item["name"]: item for item in data.get("skills", [])}

    upstream_lookup = load_upstream_lookup()
    skills = []
    if SKILLS_DIR.exists():
        for d in sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir()):
            sm = d / "SKILL.md"
            if not sm.exists():
                continue
            fm = parse_frontmatter(sm)
            prev = existing.get(d.name, {})
            up = upstream_lookup.get(d.name, {})
            category = prev.get("category") or fm.get("category") or "设计、RPA 自动化与 Skill 工程"
            summary = prev.get("summary") or fm.get("description") or f"{d.name} Agent Skill"
            summary = re.sub(r"\s+", " ", summary).strip()
            if len(summary) > 110:
                summary = summary[:108].rstrip("，。,. ") + "。"

            entry = {
                "name": d.name,
                "category": category,
                "repo": repo_name,
                "subdir": f"skills/{d.name}",
                "summary": summary,
                "keywords": prev.get("keywords", [category]),
                "license": up.get("license") or prev.get("license", "MIT"),
                "upstream_repo": up.get("upstream_repo") or prev.get("upstream_repo", f"sjzdm5735-arch/{repo_name}"),
                "upstream_author": up.get("upstream_author") or prev.get("upstream_author", "CYZ (本仓工具)"),
                "upstream_url": up.get("upstream_url")
                or prev.get("upstream_url", f"https://github.com/sjzdm5735-arch/{repo_name}/tree/main/skills/{d.name}"),
                "upstream_subpath": up.get("upstream_subpath") or prev.get("upstream_subpath", f"skills/{d.name}"),
            }
            if up.get("upstream_commit") or prev.get("upstream_commit"):
                entry["upstream_commit"] = up.get("upstream_commit") or prev.get("upstream_commit")
            skills.append(entry)

    catalog = {
        "schema_version": "1.3",
        "updated": date.today().isoformat(),
        "curator": "CYZ",
        "github_account": "sjzdm5735-arch",
        "catalog": repo_name,
        "visibility": visibility,
        "collection_notice": "第三方收录技能著作权归各原作者所有，详见各条目 upstream_repo 及子目录 LICENSE/NOTICE。",
        "homepage": f"https://github.com/sjzdm5735-arch/{repo_name}",
        "skills": skills,
    }
    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    update_readme_markers(catalog, visibility)
    return catalog


def render_catalog_markdown(skills: list[dict], visibility: str) -> str:
    if not skills:
        return "> 当前仓库已完成目录初始化，使用 `python3 scripts/collect_skill.py` 一键收录新 Skill 或脚本。\n"

    by_cat: dict[str, list[dict]] = {}
    for s in skills:
        by_cat.setdefault(s["category"], []).append(s)

    ordered_cats = [c for c in CATEGORY_ORDER if c in by_cat] + [
        c for c in sorted(by_cat) if c not in CATEGORY_ORDER
    ]

    blocks = [f"**当前已收录：{len(skills)} 个标准 Skill / 工具包**（分属 {len(ordered_cats)} 大实战场景）。\n"]
    for cat in ordered_cats:
        items = sorted(by_cat[cat], key=lambda x: x["name"])
        blocks.append(f"### {cat}（{len(items)}）\n")
        if visibility == "public":
            blocks.append("| Skill | 用途说明 | 原作者 / 上游仓库 | 协议 |")
            blocks.append("|---|---|---|---|")
            for it in items:
                up_repo = it.get("upstream_repo", "")
                up_url = it.get("upstream_url", "")
                lic = it.get("license", "MIT")
                source_cell = f"[{up_repo}]({up_url})" if up_url else up_repo
                blocks.append(f"| [{it['name']}](skills/{it['name']}) | {it['summary']} | {source_cell} | `{lic}` |")
        else:
            blocks.append("| Skill | 用途说明 |")
            blocks.append("|---|---|")
            for it in items:
                blocks.append(f"| [{it['name']}](skills/{it['name']}) | {it['summary']} |")
        blocks.append("")
    return "\n".join(blocks).strip() + "\n"


def update_readme_markers(catalog: dict, visibility: str) -> None:
    if not README_PATH.exists():
        return
    text = README_PATH.read_text(encoding="utf-8")
    start_tag = "<!-- CATALOG:START -->"
    end_tag = "<!-- CATALOG:END -->"
    if start_tag in text and end_tag in text:
        rendered = render_catalog_markdown(catalog["skills"], visibility)
        pattern = re.compile(re.escape(start_tag) + r".*?" + re.escape(end_tag), re.DOTALL)
        text = pattern.sub(f"{start_tag}\n\n{rendered}\n{end_tag}", text)
        README_PATH.write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild skills.json and README catalog section.")
    default_repo = ROOT.name
    default_vis = "private" if "vault" in default_repo else "public"
    parser.add_argument("--repo-name", default=default_repo)
    parser.add_argument("--visibility", choices=["public", "private"], default=default_vis)
    args = parser.parse_args()
    cat = rebuild(args.repo_name, args.visibility)
    print(f"Rebuilt {CATALOG_PATH} with {len(cat['skills'])} skills.")


if __name__ == "__main__":
    main()
