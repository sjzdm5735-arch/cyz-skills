#!/usr/bin/env python3
"""Check and synchronize updates from original upstream author repositories in UPSTREAM_SOURCES.json.

Usage:
  # 1. Check all upstream repositories for new author commits (read-only)
  python3 scripts/sync_upstream.py --check --write-report docs/upstream-status.md

  # 2. Pull & sync any updated upstream repositories, run tests, and optionally git push
  python3 scripts/sync_upstream.py --sync --write-report docs/upstream-status.md [--push]

  # 3. Force sync a single upstream repository
  python3 scripts/sync_upstream.py --sync --repo wangge-dev/github-radar --force
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM_PATH = ROOT / "UPSTREAM_SOURCES.json"

SKIP_DIRS = {".git", ".github", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv", "项目文档", "设计参考", "downloads"}
SKIP_REL_PREFIXES = ("resources/bridge-runtime/", "resources/browser-extension/")
SKIP_FILENAMES = {
    ".DS_Store",
    "alipay-coffee.jpg",
    "contact-wechat.png",
    "wechat-secondary.png",
    "banner.png",
    "banner.svg",
    "logo.png",
    "logo-doubao-v3.png",
    "project-banner.png",
    "shangzhi-cover.png",
    "promotion-diagnosis-mascot.png",
    "data-lens-capabilities.png",
    "data-lens-delivery.png",
    "data-lens-hero.png",
    "data-lens-report-desktop.png",
    "data-lens-report-detail.png",
    "data-lens-report-mobile.png",
    "overview.png",
    "weekly.png",
}

FUNNEL_PATTERNS = [
    r".*t2vq6a99kv\.feishuapp\.com.*",
    r".*my\.feishu\.cn/wiki/DJMRwTyK2ifkkmk5FHPcZeP3nwc.*",
    r".*my\.feishu\.cn/docx/YmlJd9bWRocS8VxEE8JcSjLvnnf.*",
    r".*inkroom\.ai.*",
]
FUNNEL_RX = re.compile("|".join(f"(?:{p})" for p in FUNNEL_PATTERNS))


def get_github_token() -> str:
    for env_key in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""


def fetch_latest_commit(repo: str, branch: str, token: str) -> dict:
    import time
    url = f"https://api.github.com/repos/{repo}/commits/{branch}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "cyz-skills-upstream-sync",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            msg = (data.get("commit", {}).get("message") or "").splitlines()[0][:80]
            cdate = data.get("commit", {}).get("committer", {}).get("date", "")
            return {"sha": data["sha"], "date": cdate, "message": msg}
        except Exception as exc:
            last_err = exc
            time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Failed after 3 retries: {last_err}")


def sanitize_synced_file(path: Path) -> None:
    if path.name in {"LICENSE", "NOTICE", "NOTICE.md", "data.json", "package-lock.json", "pnpm-lock.yaml"}:
        return
    if path.suffix.lower() not in {".md", ".py", ".json", ".yaml", ".yml", ".txt"}:
        return
    raw = path.read_text(encoding="utf-8", errors="ignore")
    lines = [ln for ln in raw.splitlines() if not FUNNEL_RX.search(ln)]
    cleaned = "\n".join(lines) + "\n"
    if cleaned != raw:
        path.write_text(cleaned, encoding="utf-8")


def fix_relative_links(skill_dir: Path, upstream_repo: str, branch: str, subpath: str) -> None:
    link_rx = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")
    base_prefix = "" if subpath == "." else f"{subpath.strip('/')}/"
    for md in skill_dir.rglob("*.md"):
        if "upstream" in md.relative_to(skill_dir).parts:
            continue
        txt = md.read_text(encoding="utf-8-sig")
        text_parts = re.split(r"(```.*?```)", txt, flags=re.DOTALL)
        changed = False
        for i in range(0, len(text_parts), 2):
            def repl(m: re.Match) -> str:
                nonlocal changed
                label, target = m.group(1), m.group(2).strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    return m.group(0)
                clean_t = target.split("#", 1)[0].strip()
                if not clean_t or (md.parent / clean_t).exists():
                    return m.group(0)
                changed = True
                return f"[{label}](https://github.com/{upstream_repo}/blob/{branch}/{base_prefix}{clean_t.lstrip('./')})"
            text_parts[i] = link_rx.sub(repl, text_parts[i])
        if changed:
            md.write_text("".join(text_parts), encoding="utf-8")


def update_attribution_commit_in_readme(readme_path: Path, repo: str, new_sha: str) -> None:
    if not readme_path.exists():
        return
    txt = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"\[`[0-9a-f]{7,12}`\]\(https://github\.com/" + re.escape(repo) + r"/commit/[0-9a-f]{7,40}\)"
    )
    replacement = f"[`{new_sha[:10]}`](https://github.com/{repo}/commit/{new_sha})"
    new_txt = pattern.sub(replacement, txt)
    if new_txt != txt:
        readme_path.write_text(new_txt, encoding="utf-8")


def sync_one_source(src_entry: dict, latest_info: dict) -> list[str]:
    repo = src_entry["upstream_repo"]
    branch = src_entry.get("branch", "main")
    new_sha = latest_info["sha"]
    synced_skills: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        clone_dir = Path(tmp) / "upstream"
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", branch, f"https://github.com/{repo}.git", str(clone_dir)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        for mapping in src_entry.get("mappings", []):
            skill_name = mapping["skill_name"]
            sub = mapping.get("upstream_subpath", ".")
            up_dir = clone_dir if sub == "." else (clone_dir / sub)
            if not up_dir.exists():
                raise RuntimeError(f"Upstream subpath '{sub}' missing in {repo}@{new_sha[:10]}")

            local_dir = ROOT / mapping["local_subdir"]
            # Preserve local curated README.md, SKILL.md (if upstream has none), and agents/openai.yaml (if upstream has none)
            preserved_readme = (local_dir / "README.md").read_text(encoding="utf-8") if (local_dir / "README.md").exists() else None
            upstream_has_skill_md = (up_dir / "SKILL.md").exists()
            preserved_skill_md = (
                (local_dir / "SKILL.md").read_text(encoding="utf-8")
                if (not upstream_has_skill_md and (local_dir / "SKILL.md").exists())
                else None
            )
            upstream_has_openai = (up_dir / "agents/openai.yaml").exists()
            preserved_openai = (
                (local_dir / "agents/openai.yaml").read_text(encoding="utf-8")
                if (not upstream_has_openai and (local_dir / "agents/openai.yaml").exists())
                else None
            )

            if local_dir.exists():
                shutil.rmtree(local_dir)
            local_dir.mkdir(parents=True, exist_ok=True)

            for item in up_dir.rglob("*"):
                if ".git" in item.parts:
                    continue
                rel = item.relative_to(up_dir)
                if rel.parts[0] in SKIP_DIRS:
                    continue
                if any(rel.as_posix().startswith(pref) for pref in SKIP_REL_PREFIXES):
                    continue
                if item.name in SKIP_FILENAMES:
                    continue
                target = local_dir / rel
                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, target)
                    sanitize_synced_file(target)

            # Ensure root LICENSE/NOTICE from upstream repo are preserved if subpath didn't carry one
            if not (local_dir / "LICENSE").exists() and (clone_dir / "LICENSE").exists():
                shutil.copy2(clone_dir / "LICENSE", local_dir / "LICENSE")
            if not (local_dir / "NOTICE").exists() and (clone_dir / "NOTICE").exists():
                shutil.copy2(clone_dir / "NOTICE", local_dir / "NOTICE")

            # Restore curated wrapper files & ensure SKILL.md frontmatter name matches directory
            if preserved_readme:
                if (local_dir / "README.md").exists() and skill_name == "ecommerce-batch-listing":
                    shutil.copy2(local_dir / "README.md", local_dir / "UPSTREAM_README.md")
                (local_dir / "README.md").write_text(preserved_readme, encoding="utf-8")
            update_attribution_commit_in_readme(local_dir / "README.md", repo, new_sha)

            if preserved_skill_md:
                (local_dir / "SKILL.md").write_text(preserved_skill_md, encoding="utf-8")
            elif (local_dir / "SKILL.md").exists():
                stxt = (local_dir / "SKILL.md").read_text(encoding="utf-8-sig")
                stxt = re.sub(r"(?m)^name:\s*[^\r\n]+$", f"name: {skill_name}", stxt, count=1)
                (local_dir / "SKILL.md").write_text(stxt, encoding="utf-8")

            if preserved_openai:
                (local_dir / "agents").mkdir(parents=True, exist_ok=True)
                (local_dir / "agents/openai.yaml").write_text(preserved_openai, encoding="utf-8")

            fix_relative_links(local_dir, repo, branch, sub)
            synced_skills.append(skill_name)

    src_entry["synced_commit"] = new_sha
    src_entry["synced_commit_date"] = latest_info["date"]
    src_entry["last_checked_date"] = date.today().isoformat()
    return synced_skills


def render_status_report(rows: list[dict]) -> str:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# 上游原作者仓库更新巡检报告",
        "",
        f"- **最近巡检时间**：`{now_str}`",
        f"- **追踪上游仓库总数**：**{len(rows)}** 个",
        "",
        "| 上游仓库 | 原作者 | 协议 | 当前同步 Commit | 上游最新 Commit | 状态 | 最新提交时间 / 说明 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        repo = r["repo"]
        url = f"https://github.com/{repo}"
        synced_short = r["synced"][:10]
        latest_short = r["latest"][:10] if r["latest"] else "ERR"
        lines.append(
            f"| [{repo}]({url}) | {r['author']} | `{r['license']}` | "
            f"`{synced_short}` | `{latest_short}` | {r['status']} | {r['note']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Check and sync upstream open-source Skill repositories.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Only check upstream repositories for updates")
    mode.add_argument("--sync", action="store_true", help="Pull and sync updated upstream repositories")
    parser.add_argument("--repo", help="Filter to a single upstream owner/repo")
    parser.add_argument("--force", action="store_true", help="Force re-sync even if commit SHA matches")
    parser.add_argument("--write-report", help="Write markdown status report to relative/absolute file path")
    parser.add_argument("--push", action="store_true", help="Commit and push synced updates if tests pass")
    args = parser.parse_args()

    if not UPSTREAM_PATH.exists():
        sys.exit(f"Missing {UPSTREAM_PATH}")

    registry = json.loads(UPSTREAM_PATH.read_text(encoding="utf-8"))
    sources = registry.get("sources", [])
    if args.repo:
        sources = [s for s in sources if s["upstream_repo"].lower() == args.repo.lower()]
        if not sources:
            sys.exit(f"Repo '{args.repo}' not found in UPSTREAM_SOURCES.json")

    token = get_github_token()

    def check_entry(entry: dict) -> tuple[dict, dict | None, str | None]:
        try:
            info = fetch_latest_commit(entry["upstream_repo"], entry.get("branch", "main"), token)
            return entry, info, None
        except Exception as exc:
            return entry, None, str(exc)

    checked: list[tuple[dict, dict | None, str | None]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for res in ex.map(check_entry, sources):
            checked.append(res)

    report_rows: list[dict] = []
    updated_repos: list[str] = []

    for entry, info, err in checked:
        repo = entry["upstream_repo"]
        synced_sha = entry.get("synced_commit", "")
        if err or not info:
            status = "⚠️ 检查失败"
            note = err or "Unknown error"
            latest_sha = ""
        elif info["sha"] != synced_sha or args.force:
            if args.sync:
                skills_updated = sync_one_source(entry, info)
                updated_repos.append(repo)
                status = "✅ 已自动同步"
                note = f"{info['date'][:10]} · 已同步 {len(skills_updated)} 个 Skill ({info['message']})"
                synced_sha = info["sha"]
            else:
                updated_repos.append(repo)
                status = "🔄 有新更新"
                note = f"{info['date'][:10]} · {info['message']}"
            latest_sha = info["sha"]
        else:
            entry["last_checked_date"] = date.today().isoformat()
            status = "🟢 已是最新"
            note = f"{info['date'][:10]} · {info['message']}"
            latest_sha = info["sha"]

        print(f"{status:10} | {repo:45} | synced={synced_sha[:10]} | latest={latest_sha[:10]}")
        report_rows.append(
            {
                "repo": repo,
                "author": entry.get("author", ""),
                "license": entry.get("license", ""),
                "synced": synced_sha,
                "latest": latest_sha,
                "status": status,
                "note": note.replace("|", "/"),
            }
        )

    registry["updated"] = date.today().isoformat()
    UPSTREAM_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.write_report:
        rpath = Path(args.write_report)
        if not rpath.is_absolute():
            rpath = ROOT / rpath
        rpath.parent.mkdir(parents=True, exist_ok=True)
        rpath.write_text(render_status_report(report_rows), encoding="utf-8")
        print(f"📝 Wrote upstream status report to {rpath}")

    if args.sync and updated_repos:
        subprocess.run([sys.executable, str(ROOT / "scripts/rebuild_catalog.py")], cwd=ROOT, check=True)
        subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT, check=True)
        print(f"✅ Synced {len(updated_repos)} upstream repo(s) and passed all contract tests!")

        if args.push:
            subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True)
            st = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
            if st:
                repos_label = ", ".join(updated_repos[:3]) + ("..." if len(updated_repos) > 3 else "")
                subprocess.run(["git", "commit", "-m", f"chore(sync): sync upstream updates ({repos_label})"], cwd=ROOT, check=True)
                subprocess.run(["git", "push"], cwd=ROOT, check=True)
                print("🚀 Pushed synced updates to GitHub!")


if __name__ == "__main__":
    main()
