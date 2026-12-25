#!/usr/bin/env python3
"""CYZ Dual-Repo Skill & Script Collector.

Routes external open-source skills/scripts to `cyz-skills` (public)
and proprietary/in-house skills/scripts to `cyz-skills-vault` (private),
performing standardization, secret/privacy scanning, catalog rebuild, tests, and optional git push.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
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

SKIP_NAMES = {".git", ".github", "__pycache__", ".pytest_cache", "node_modules", ".venv", ".DS_Store"}

MIT_TEMPLATE = """MIT License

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
    # Clone automatically from GitHub if missing locally
    sibling.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["gh", "repo", "clone", f"{GH_USER}/{repo_name}", str(sibling)],
        check=True,
    )
    return sibling


def scan_for_secrets(directory: Path) -> list[str]:
    findings: list[str] = []
    for f in sorted(directory.rglob("*")):
        if not f.is_file() or f.name in {"data.json", "package-lock.json"}:
            continue
        if f.suffix.lower() not in {".md", ".py", ".json", ".yaml", ".yml", ".txt", ".sh", ".js", ".ts"}:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        for label, rx in SECRET_PATTERNS:
            m = rx.search(text)
            if m:
                snippet = m.group(0)[:18] + "..."
                findings.append(f"{f.relative_to(directory)} [{label}]: {snippet}")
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


def standardize_skill_package(
    skill_dir: Path,
    skill_name: str,
    summary: str,
    category: str,
    repo_name: str,
) -> None:
    sm = skill_dir / "SKILL.md"
    if not sm.exists():
        sm.write_text(
            f"---\nname: {skill_name}\ndescription: {summary}\n---\n\n# {skill_name}\n\n{summary}\n",
            encoding="utf-8",
        )
    else:
        txt = sm.read_text(encoding="utf-8-sig")
        if re.search(r"(?m)^name:\s*[^\r\n]+$", txt):
            txt = re.sub(r"(?m)^name:\s*[^\r\n]+$", f"name: {skill_name}", txt, count=1)
        else:
            txt = f"---\nname: {skill_name}\ndescription: {summary}\n---\n\n" + txt
        sm.write_text(txt, encoding="utf-8")

    if not (skill_dir / "LICENSE").exists():
        (skill_dir / "LICENSE").write_text(MIT_TEMPLATE, encoding="utf-8")

    if not (skill_dir / "README.md").exists():
        (skill_dir / "README.md").write_text(
            f"# {skill_name}\n\n{summary}\n\n- **分类**：{category}\n\n"
            f"## 安装\n\n```bash\ngit clone https://github.com/{GH_USER}/{repo_name}.git\n"
            f"cp -R {repo_name}/skills/{skill_name} ~/.agents/skills/{skill_name}\n```\n\n"
            "## 开源协议\n\n[MIT](LICENSE)\n",
            encoding="utf-8",
        )

    openai_yaml = skill_dir / "agents" / "openai.yaml"
    if not openai_yaml.exists():
        openai_yaml.parent.mkdir(parents=True, exist_ok=True)
        short_desc = summary.rstrip("。.")[:48]
        openai_yaml.write_text(
            "interface:\n"
            f'  display_name: "{skill_name}"\n'
            f'  short_description: "{short_desc}"\n'
            f'  default_prompt: "Use ${skill_name} to run this skill workflow."\n',
            encoding="utf-8",
        )


def upsert_catalog_metadata(repo_root: Path, skill_name: str, category: str, summary: str) -> None:
    cat_path = repo_root / "skills.json"
    if cat_path.exists():
        data = json.loads(cat_path.read_text(encoding="utf-8"))
    else:
        data = {"skills": []}
    by_name = {s["name"]: s for s in data.get("skills", [])}
    entry = by_name.get(skill_name, {})
    entry.update(
        {
            "name": skill_name,
            "category": category,
            "repo": repo_root.name,
            "subdir": f"skills/{skill_name}",
            "summary": summary,
            "keywords": entry.get("keywords", [category]),
            "license": entry.get("license", "MIT"),
        }
    )
    by_name[skill_name] = entry
    data["skills"] = sorted(by_name.values(), key=lambda x: x["name"])
    cat_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect a Skill or script into CYZ GitHub repositories.")
    src_group = parser.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--from-dir", help="Local directory containing a Skill")
    src_group.add_argument("--from-github", help="GitHub owner/repo or HTTPS URL")
    src_group.add_argument("--from-script", help="Single standalone script (.py/.sh/.js/.ts) to wrap as a Skill")

    parser.add_argument("--subpath", help="Optional subdirectory inside --from-github repository")
    parser.add_argument("--name", help="Override target skill slug (kebab-case)")
    parser.add_argument("--category", default="设计、RPA 自动化与 Skill 工程", help="Catalog category name")
    parser.add_argument("--summary", help="One-sentence Chinese summary of the Skill")
    parser.add_argument(
        "--target",
        choices=["public", "vault"],
        default="public",
        help="public -> cyz-skills (open-source collected); vault -> cyz-skills-vault (private in-house)",
    )
    parser.add_argument("--repo-dir", help="Explicit local checkout directory of target repository")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite if skill already exists")
    parser.add_argument("--push", action="store_true", help="Commit and push to GitHub after tests pass")
    args = parser.parse_args()

    repo_root = resolve_target_repo(args.target, args.repo_dir)
    skills_root = repo_root / "skills"
    skills_root.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        if args.from_dir:
            src_dir = Path(args.from_dir).expanduser().resolve()
            if not src_dir.is_dir():
                sys.exit(f"Directory not found: {src_dir}")
            skill_name = args.name or src_dir.name
        elif args.from_github:
            gh_ref = args.from_github.strip()
            if not gh_ref.startswith(("http://", "https://")):
                gh_ref = f"https://github.com/{gh_ref.strip('/')}.git"
            clone_dir = tmp_path / "cloned"
            subprocess.run(["git", "clone", "--depth", "1", gh_ref, str(clone_dir)], check=True)
            src_dir = (clone_dir / args.subpath) if args.subpath else clone_dir
            if not src_dir.is_dir():
                sys.exit(f"Subpath not found in cloned repo: {src_dir}")
            default_slug = Path(args.subpath).name if args.subpath else Path(gh_ref.rstrip("/")).stem
            skill_name = args.name or default_slug
        else:
            script_file = Path(args.from_script).expanduser().resolve()
            if not script_file.is_file():
                sys.exit(f"Script file not found: {script_file}")
            skill_name = args.name or script_file.stem.replace("_", "-").lower()
            src_dir = tmp_path / skill_name
            (src_dir / "scripts").mkdir(parents=True, exist_ok=True)
            shutil.copy2(script_file, src_dir / "scripts" / script_file.name)
            summary_text = args.summary or f"执行 {script_file.name} 自动化脚本任务。"
            (src_dir / "SKILL.md").write_text(
                f"---\nname: {skill_name}\ndescription: {summary_text}\n---\n\n"
                f"# {skill_name}\n\n## 执行入口\n\n运行配套脚本 `scripts/{script_file.name}` 完成确定性处理。\n",
                encoding="utf-8",
            )

        skill_name = re.sub(r"[^a-z0-9-]+", "-", skill_name.lower()).strip("-")
        dst_dir = skills_root / skill_name
        if dst_dir.exists() and not args.overwrite:
            sys.exit(f"Skill '{skill_name}' already exists in {repo_root.name}. Pass --overwrite to update.")

        stage_skill = tmp_path / "staged"
        copy_filtered(src_dir, stage_skill)

        # Extract description from SKILL.md if summary not explicitly supplied
        summary = args.summary
        if not summary and (stage_skill / "SKILL.md").exists():
            txt = (stage_skill / "SKILL.md").read_text(encoding="utf-8-sig")
            m = re.search(r"(?m)^description:\s*([^\r\n]+)$", txt)
            if m and m.group(1).strip() not in {">", ">-", "|", "|-"}:
                summary = m.group(1).strip().strip('"\'')
        summary = summary or f"{skill_name} 实战工作流与自动化工具包。"

        standardize_skill_package(stage_skill, skill_name, summary, args.category, repo_root.name)

        findings = scan_for_secrets(stage_skill)
        if findings:
            print("❌ Secret / privacy scan blocked collection:", file=sys.stderr)
            for item in findings:
                print(f"  - {item}", file=sys.stderr)
            sys.exit(2)

        copy_filtered(stage_skill, dst_dir)
        upsert_catalog_metadata(repo_root, skill_name, args.category, summary)

    # Rebuild catalog & README and run repository contract tests
    subprocess.run([sys.executable, str(repo_root / "scripts" / "rebuild_catalog.py")], cwd=repo_root, check=True)
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=repo_root, check=True)

    print(f"✅ Collected '{skill_name}' into {repo_root} ({args.target})")

    if args.push:
        subprocess.run(["git", "add", "-A"], cwd=repo_root, check=True)
        status = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo_root, text=True).strip()
        if status:
            subprocess.run(
                ["git", "commit", "-m", f"feat(skills): collect {skill_name}"],
                cwd=repo_root,
                check=True,
            )
            subprocess.run(["git", "push"], cwd=repo_root, check=True)
            print(f"🚀 Pushed '{skill_name}' to https://github.com/{GH_USER}/{repo_root.name}")
        else:
            print("ℹ️ No git changes to push.")


if __name__ == "__main__":
    main()
