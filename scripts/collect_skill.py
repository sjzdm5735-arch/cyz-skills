#!/usr/bin/env python3
"""CYZ Dual-Repo Skill & Script Collector (v2 with full upstream author attribution & UPSTREAM_SOURCES registration)."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

THIS_REPO = Path(__file__).resolve().parents[1]
GH_USER = "sjzdm5735-arch"

SECRET_PATTERNS = [
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b")),
    ("GitHub Fine-Grained PAT", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("OpenAI / API Secret Key", re.compile(r"\bsk-[A-Za-z0-9_-]{24,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Hardcoded Cookie Header", re.compile(r"(?i)cookie\s*[:=]\s*['\"][^'\"]{40,}['\"]")),
    ("Local macOS Home Path", re.compile(r"/Users/(?!username|example|demo|user)[A-Za-z0-9._-]+/")),
]

SKIP_NAMES = {".git", ".github", "__pycache__", ".pytest_cache", "node_modules", ".venv", ".DS_Store", "downloads"}

MIT_SELF_TEMPLATE = """MIT License

Copyright (c) 2026 CYZ

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""


def resolve_target_repo(target: str, explicit_repo_dir: str | None) -> Path:
    if explicit_repo_dir:
        return Path(explicit_repo_dir).expanduser().resolve()
    repo_name = "cyz-skills" if target == "public" else "cyz-skills-vault"
    if THIS_REPO.name == repo_name:
        return THIS_REPO
    sibling = THIS_REPO.parent / repo_name
    if sibling.exists():
        return sibling
    sibling.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["gh", "repo", "clone", f"{GH_USER}/{repo_name}", str(sibling)], check=True)
    return sibling


def parse_github_slug(gh_ref: str) -> str:
    s = gh_ref.strip().rstrip("/")
    s = re.sub(r"^https?://github\.com/", "", s)
    s = re.sub(r"\.git$", "", s)
    parts = [p for p in s.split("/") if p]
    if len(parts) < 2:
        raise ValueError(f"Invalid GitHub repository reference: {gh_ref}")
    return f"{parts[0]}/{parts[1]}"


def scan_for_secrets(directory: Path) -> list[str]:
    findings: list[str] = []
    for f in sorted(directory.rglob("*")):
        if not f.is_file() or f.name in {"data.json", "package-lock.json", "pnpm-lock.yaml"}:
            continue
        if f.suffix.lower() not in {".md", ".py", ".json", ".yaml", ".yml", ".txt", ".sh", ".js", ".ts"}:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        for label, rx in SECRET_PATTERNS:
            m = rx.search(text)
            if m:
                findings.append(f"{f.relative_to(directory)} [{label}]: {m.group(0)[:18]}...")
    return findings


def copy_filtered(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in SKIP_NAMES:
            continue
        target = dst / item.name
        if item.is_dir():
            copy_filtered(item, target)
        else:
            shutil.copy2(item, target)


def register_upstream_source(
    repo_root: Path,
    upstream_slug: str,
    author: str,
    branch: str,
    license_spdx: str,
    commit_sha: str,
    commit_date: str,
    skill_name: str,
    subpath: str,
) -> None:
    reg_path = repo_root / "UPSTREAM_SOURCES.json"
    if reg_path.exists():
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
    else:
        reg = {"schema_version": "1.0", "sources": []}

    by_repo = {s["upstream_repo"]: s for s in reg.get("sources", [])}
    entry = by_repo.get(
        upstream_slug,
        {
            "upstream_repo": upstream_slug,
            "upstream_url": f"https://github.com/{upstream_slug}",
            "author": author,
            "branch": branch,
            "license": license_spdx,
            "mappings": [],
        },
    )
    entry["synced_commit"] = commit_sha
    entry["synced_commit_date"] = commit_date
    entry["last_checked_date"] = date.today().isoformat()

    mappings = {m["skill_name"]: m for m in entry.get("mappings", [])}
    mappings[skill_name] = {
        "skill_name": skill_name,
        "upstream_subpath": subpath or ".",
        "local_subdir": f"skills/{skill_name}",
    }
    entry["mappings"] = sorted(mappings.values(), key=lambda x: x["skill_name"])
    by_repo[upstream_slug] = entry

    reg["updated"] = date.today().isoformat()
    reg["upstream_count"] = len(by_repo)
    reg["sources"] = sorted(by_repo.values(), key=lambda x: x["upstream_repo"].lower())
    reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect a Skill or script into CYZ GitHub repositories.")
    src_group = parser.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--from-dir", help="Local directory containing a Skill")
    src_group.add_argument("--from-github", help="GitHub owner/repo or HTTPS URL")
    src_group.add_argument("--from-script", help="Single standalone script (.py/.sh/.js/.ts) to wrap as a Skill")

    parser.add_argument("--subpath", help="Optional subdirectory inside --from-github repository")
    parser.add_argument("--name", help="Override target skill slug (kebab-case)")
    parser.add_argument("--author", help="Original author name (auto-detected for --from-github)")
    parser.add_argument("--category", default="设计、RPA 自动化与 Skill 工程", help="Catalog category name")
    parser.add_argument("--summary", help="One-sentence Chinese summary of the Skill")
    parser.add_argument("--allow-unlicensed", action="store_true", help="Allow collecting unlicensed repo (use only with explicit authorization)")
    parser.add_argument("--target", choices=["public", "vault"], default="public", help="public -> cyz-skills; vault -> cyz-skills-vault")
    parser.add_argument("--repo-dir", help="Explicit local checkout directory of target repository")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite if skill already exists")
    parser.add_argument("--push", action="store_true", help="Commit and push to GitHub after tests pass")
    args = parser.parse_args()

    repo_root = resolve_target_repo(args.target, args.repo_dir)
    skills_root = repo_root / "skills"
    skills_root.mkdir(parents=True, exist_ok=True)

    upstream_slug = ""
    upstream_branch = "main"
    upstream_license = "MIT"
    upstream_commit = ""
    upstream_date = date.today().isoformat()
    upstream_author = args.author or ""

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        if args.from_github:
            upstream_slug = parse_github_slug(args.from_github)
            # Check upstream license & metadata via gh api
            meta = json.loads(subprocess.check_output(["gh", "api", f"repos/{upstream_slug}"], text=True))
            upstream_branch = meta.get("default_branch", "main")
            lic_id = (meta.get("license") or {}).get("spdx_id") or "NONE"
            if args.target == "public" and lic_id in {"NONE", "NOASSERTION"} and not args.allow_unlicensed:
                sys.exit(
                    f"❌ Upstream {upstream_slug} has no clear open-source license ({lic_id}). "
                    "Refusing to publish to public cyz-skills without --allow-unlicensed (or use --target vault for private reference)."
                )
            upstream_license = lic_id if lic_id not in {"NONE", "NOASSERTION"} else "Custom"
            upstream_author = upstream_author or upstream_slug.split("/")[0]

            clone_dir = tmp_path / "cloned"
            subprocess.run(["git", "clone", "--depth", "1", f"https://github.com/{upstream_slug}.git", str(clone_dir)], check=True)
            upstream_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=clone_dir, text=True).strip()
            upstream_date = subprocess.check_output(["git", "log", "-1", "--format=%cI"], cwd=clone_dir, text=True).strip()

            src_dir = (clone_dir / args.subpath) if args.subpath else clone_dir
            if not src_dir.is_dir():
                sys.exit(f"Subpath not found in cloned repo: {src_dir}")
            default_slug = Path(args.subpath).name if args.subpath else upstream_slug.split("/")[1]
            skill_name = args.name or default_slug

            stage_skill = tmp_path / "staged"
            copy_filtered(src_dir, stage_skill)
            if not (stage_skill / "LICENSE").exists() and (clone_dir / "LICENSE").exists():
                shutil.copy2(clone_dir / "LICENSE", stage_skill / "LICENSE")
            if not (stage_skill / "NOTICE").exists() and (clone_dir / "NOTICE").exists():
                shutil.copy2(clone_dir / "NOTICE", stage_skill / "NOTICE")

        elif args.from_dir:
            src_dir = Path(args.from_dir).expanduser().resolve()
            if not src_dir.is_dir():
                sys.exit(f"Directory not found: {src_dir}")
            skill_name = args.name or src_dir.name
            stage_skill = tmp_path / "staged"
            copy_filtered(src_dir, stage_skill)
        else:
            script_file = Path(args.from_script).expanduser().resolve()
            if not script_file.is_file():
                sys.exit(f"Script file not found: {script_file}")
            skill_name = args.name or script_file.stem.replace("_", "-").lower()
            stage_skill = tmp_path / "staged"
            (stage_skill / "scripts").mkdir(parents=True, exist_ok=True)
            shutil.copy2(script_file, stage_skill / "scripts" / script_file.name)
            summary_text = args.summary or f"执行 {script_file.name} 自动化脚本任务。"
            (stage_skill / "SKILL.md").write_text(
                f"---\nname: {skill_name}\ndescription: {summary_text}\n---\n\n"
                f"# {skill_name}\n\n## 执行入口\n\n运行配套脚本 `scripts/{script_file.name}` 完成确定性处理。\n",
                encoding="utf-8",
            )

        skill_name = re.sub(r"[^a-z0-9-]+", "-", skill_name.lower()).strip("-")
        dst_dir = skills_root / skill_name
        if dst_dir.exists() and not args.overwrite:
            sys.exit(f"Skill '{skill_name}' already exists in {repo_root.name}. Pass --overwrite to update.")

        summary = args.summary
        if not summary and (stage_skill / "SKILL.md").exists():
            txt = (stage_skill / "SKILL.md").read_text(encoding="utf-8-sig")
            m = re.search(r"(?m)^description:\s*([^\r\n]+)$", txt)
            if m and m.group(1).strip() not in {">", ">-", "|", "|-"}:
                summary = m.group(1).strip().strip('"\'')
        summary = summary or f"{skill_name} 实战工作流与自动化工具包。"

        # Ensure SKILL.md
        sm = stage_skill / "SKILL.md"
        if not sm.exists():
            sm.write_text(
                f"---\nname: {skill_name}\ndescription: {summary}\n---\n\n# {skill_name}\n\n{summary}\n",
                encoding="utf-8",
            )
        else:
            stxt = sm.read_text(encoding="utf-8-sig")
            if re.search(r"(?m)^name:\s*[^\r\n]+$", stxt):
                stxt = re.sub(r"(?m)^name:\s*[^\r\n]+$", f"name: {skill_name}", stxt, count=1)
            else:
                stxt = f"---\nname: {skill_name}\ndescription: {summary}\n---\n\n" + stxt
            sm.write_text(stxt, encoding="utf-8")

        if not (stage_skill / "LICENSE").exists():
            (stage_skill / "LICENSE").write_text(MIT_SELF_TEMPLATE, encoding="utf-8")

        # Write attribution-aware README.md
        if upstream_slug:
            sub = args.subpath or "."
            tree_url = f"https://github.com/{upstream_slug}" if sub == "." else f"https://github.com/{upstream_slug}/tree/{upstream_branch}/{sub}"
            attr_banner = (
                f"> **开源收录归属声明**：本技能收录自开源项目 **[{upstream_slug}]({tree_url})**"
                f"（原作者：**{upstream_author}** · 协议：**[{upstream_license}](LICENSE)** · "
                f"同步基准提交：[`{upstream_commit[:10]}`](https://github.com/{upstream_slug}/commit/{upstream_commit})），著作权归原作者所有。\n\n"
            )
        else:
            attr_banner = ""

        if not (stage_skill / "README.md").exists() or upstream_slug:
            if upstream_slug and (stage_skill / "README.md").exists():
                shutil.copy2(stage_skill / "README.md", stage_skill / "UPSTREAM_README.md")
            (stage_skill / "README.md").write_text(
                f"# {skill_name}\n\n{attr_banner}{summary}\n\n- **分类**：{args.category}\n\n"
                f"## 安装\n\n```bash\ngit clone https://github.com/{GH_USER}/{repo_root.name}.git\n"
                f"cp -R {repo_root.name}/skills/{skill_name} ~/.agents/skills/{skill_name}\n```\n\n"
                f"## 开源协议\n\n[{upstream_license}](LICENSE)\n",
                encoding="utf-8",
            )

        openai_yaml = stage_skill / "agents" / "openai.yaml"
        if not openai_yaml.exists():
            openai_yaml.parent.mkdir(parents=True, exist_ok=True)
            openai_yaml.write_text(
                "interface:\n"
                f'  display_name: "{skill_name}"\n'
                f'  short_description: "{summary[:48]}"\n'
                f'  default_prompt: "Use ${skill_name} to run this skill workflow."\n',
                encoding="utf-8",
            )

        findings = scan_for_secrets(stage_skill)
        if findings:
            print("❌ Secret / privacy scan blocked collection:", file=sys.stderr)
            for item in findings:
                print(f"  - {item}", file=sys.stderr)
            sys.exit(2)

        copy_filtered(stage_skill, dst_dir)

    if upstream_slug and args.target == "public":
        register_upstream_source(
            repo_root=repo_root,
            upstream_slug=upstream_slug,
            author=upstream_author,
            branch=upstream_branch,
            license_spdx=upstream_license,
            commit_sha=upstream_commit,
            commit_date=upstream_date,
            skill_name=skill_name,
            subpath=args.subpath or ".",
        )

    # Update category/summary in skills.json before rebuild
    cat_path = repo_root / "skills.json"
    cat_data = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.exists() else {"skills": []}
    by_name = {s["name"]: s for s in cat_data.get("skills", [])}
    prev = by_name.get(skill_name, {})
    prev.update({"name": skill_name, "category": args.category, "summary": summary})
    by_name[skill_name] = prev
    cat_data["skills"] = sorted(by_name.values(), key=lambda x: x["name"])
    cat_path.write_text(json.dumps(cat_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    subprocess.run([sys.executable, str(repo_root / "scripts/rebuild_catalog.py")], cwd=repo_root, check=True)
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=repo_root, check=True)
    print(f"✅ Collected '{skill_name}' into {repo_root} ({args.target})")

    if args.push:
        subprocess.run(["git", "add", "-A"], cwd=repo_root, check=True)
        st = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo_root, text=True).strip()
        if st:
            subprocess.run(["git", "commit", "-m", f"feat(skills): collect {skill_name}"], cwd=repo_root, check=True)
            subprocess.run(["git", "push"], cwd=repo_root, check=True)
            print(f"🚀 Pushed '{skill_name}' to https://github.com/{GH_USER}/{repo_root.name}")


if __name__ == "__main__":
    main()
