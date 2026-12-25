import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / "skills"


class RepositoryContractTests(unittest.TestCase):
    def test_catalog_matches_skill_directories(self):
        catalog = json.loads((ROOT / "skills.json").read_text(encoding="utf-8"))
        catalog_names = {item["name"] for item in catalog["skills"]}
        directory_names = {path.name for path in SKILLS_ROOT.iterdir() if path.is_dir()}
        self.assertEqual(catalog_names, directory_names)

    def test_every_skill_has_standard_package_files(self):
        for skill_dir in sorted(path for path in SKILLS_ROOT.iterdir() if path.is_dir()):
            with self.subTest(skill=skill_dir.name):
                for relative in ("SKILL.md", "README.md", "LICENSE", "agents/openai.yaml"):
                    self.assertTrue((skill_dir / relative).is_file(), f"missing {relative}")
                skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8-sig")
                name_match = re.search(r"(?m)^name:\s*([^\s]+)\s*$", skill_text)
                self.assertIsNotNone(name_match)
                self.assertEqual(name_match.group(1).strip('"\''), skill_dir.name)

    def test_markdown_relative_links_resolve(self):
        link_pattern = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
        missing = []
        for markdown in ROOT.rglob("*.md"):
            if ".git" in markdown.parts:
                continue
            text = markdown.read_text(encoding="utf-8-sig")
            # Strip fenced code blocks so inline regex/code examples are not parsed as markdown links
            text_no_fences = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
            for match in link_pattern.finditer(text_no_fences):
                target = match.group(1).strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target = target.split("#", 1)[0].strip()
                if target and not (markdown.parent / target).exists():
                    missing.append(f"{markdown.relative_to(ROOT)} -> {target}")
        self.assertEqual(missing, [])

    def test_no_commercial_funnels_or_secret_tokens(self):
        forbidden_substrings = (
            "沃朗森",
            "wolongsen",
            "AI应用实战派",
            "AI罗盘指北针",
            "你旺哥",
            "旺哥",
            "电商腿毛哥",
            "腿毛哥",
            "t2vq6a99kv.feishuapp.com",
            "my.feishu.cn/wiki/DJMRwTyK2ifkkmk5FHPcZeP3nwc",
            "inkroom.ai",
        )
        secret_rx = re.compile(r"\b(?:ghp|gho)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b")
        hits = []
        for path in ROOT.rglob("*"):
            if path.resolve() == Path(__file__).resolve():
                continue
            if not path.is_file() or ".git" in path.parts:
                continue
            if path.name in {"LICENSE", "NOTICE", "NOTICE.md", "data.json"}:
                continue
            if path.suffix.lower() not in {".md", ".py", ".json", ".yaml", ".yml", ".txt"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for value in forbidden_substrings:
                if value.lower() in text.lower():
                    hits.append(f"{path.relative_to(ROOT)}: {value}")
            if secret_rx.search(text):
                hits.append(f"{path.relative_to(ROOT)}: SECRET_TOKEN_PATTERN")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
