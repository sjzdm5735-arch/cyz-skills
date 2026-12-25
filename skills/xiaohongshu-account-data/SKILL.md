---
name: xiaohongshu-account-data
description: Collect and validate the user's own authorized Xiaohongshu Creator Center analytics using visible browser interaction and official exports, then prepare local Personal AI Workbench data. Use when the user asks to connect, inspect, refresh, or import their own Xiaohongshu creator data. Do not use for other accounts, private messages, reverse-engineered APIs, or bypassing login and platform controls.
---

# Xiaohongshu Account Data

## Safety gate

1. Confirm the account belongs to the user or they are authorized to access it.
2. Use only the visible official Creator Center at `https://creator.xiaohongshu.com/`.
3. Use a dedicated local browser profile outside the Skill, Workbench, and Vault.
4. Let the user complete QR login, CAPTCHA, phone confirmation, and account selection.
5. Never read, print, copy, intercept, or export cookies, passwords, tokens, or private API responses.
6. Stop on rate limits, permission denial, challenge pages, or ambiguous account state.

## Workflow

Run the probe before implementing or running collection:

```powershell
python <skill>/scripts/probe_creator_center.py --profile-dir <dedicated-profile>
```

The probe records only page title, URL, headings, tabs, buttons, links, and visible export-control labels. It does not collect post contents or account identifiers.

After the first authorized probe:

1. Identify official data-analysis pages and visible export buttons.
2. Record the observed routes and controls in `references/observed-surface.md`.
3. Implement exact selectors only for controls seen in the authorized account.
4. Download official Excel/CSV to a unique system temporary directory.
5. Validate required sheets, row counts, duplicate keys, dates, and numeric metrics.
6. Publish only after validation to `<Vault>/30_self_media/xiaohongshu/current.json`.
7. Keep the last valid data on partial or failed runs; remove temporary exports afterward.

Until an official export is observed and parsed, report the Skill as `probe-only`, not as automatic sync.

The verified account-overview path can now be collected and published with:

```powershell
python <skill>/scripts/collect_account_export.py --profile-dir <profile> --output-dir <system-temp>
python <skill>/scripts/publish_account_export.py --input <downloaded-xlsx> --vault-root <private-vault>
```

Account overview and content analysis exports are production-ready. Follower data and note management do not expose a verified export control, so the Skill stores only a sanitized visible-page snapshot and labels it `visible_snapshot`.

Run all currently verified modules with:

```powershell
python <skill>/scripts/collect_creator_modules.py --profile-dir <profile> --output-dir <system-temp> --modules all
python <skill>/scripts/publish_creator_modules.py --input-dir <system-temp> --vault-root <private-vault>
```

The stable store uses schema version 2 and preserves the distinction between `official_export`, `visible_snapshot`, and `not_collected` per module.

## Output boundary

Publish aggregated creator analytics and post-level performance only. Exclude private messages, follower identities, commenter identities, login material, session-bearing URLs, and raw account identifiers.
