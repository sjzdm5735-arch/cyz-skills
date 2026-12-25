# Category Lexicons

Each category lexicon is a JSON file used to group title, tag, and activity terms into ecommerce operating dimensions.

If no category is provided, the script falls back to `generic.json`.

Example usage:

```powershell
python scripts/run_search_competitor_insight.py --input-dir "<导出目录>" --keyword "自动帐篷露营" --category tent_outdoor --output-dir "<输出目录>"
```

Available draft lexicons:

- `generic`: conservative fallback for unknown categories
- `tent_outdoor`: 户外帐篷/露营
- `workwear_uniform`: 工作服/制服/团体服

Rules:

- Do not make a Skill category-specific by hard-coding one lexicon.
- Add category files only when repeated samples show stable term groups.
- Terms must be observable in titles, tags, activity text, or user-provided evidence.
- Avoid unverifiable platform concepts such as true click rate or conversion guarantee.
