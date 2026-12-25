---
name: wechat-channels-account-data
description: Collect and validate the user's own authorized WeChat Channels Assistant analytics using visible browser interaction and official exports, then prepare local Personal AI Workbench data. Use when the user asks to connect, inspect, refresh, or import their own Channels creator data. Do not use for other accounts, private messages, reverse-engineered APIs, or bypassing login and platform controls.
---

# WeChat Channels Account Data

## Safety gate

1. Confirm the video account belongs to the user or they are authorized to access it.
2. Use only the visible official Channels Assistant at `https://channels.weixin.qq.com/`.
3. Use a dedicated local browser profile outside the Skill, Workbench, and Vault.
4. Let the user complete WeChat QR login, administrator confirmation, CAPTCHA, and account selection.
5. Never read, print, copy, intercept, or export cookies, passwords, tokens, or private API responses.
6. Stop on rate limits, permission denial, challenge pages, or ambiguous account state.

## Workflow

Run the probe before implementing or running collection:

```powershell
python <skill>/scripts/probe_creator_center.py --profile-dir <dedicated-profile>
```

The probe records only page title, URL, headings, tabs, buttons, links, and visible export-control labels. It does not collect video contents or account identifiers.

After the first authorized probe:

1. Identify official data-analysis pages and visible export buttons.
2. Record the observed routes and controls in `references/observed-surface.md`.
3. Implement exact selectors only for controls seen in the authorized account.
4. Download official Excel/CSV to a unique system temporary directory.
5. Validate required sheets, row counts, duplicate keys, dates, and numeric metrics.
6. Publish only after validation to `<Vault>/30_self_media/channels/current.json`.
7. Keep the last valid data on partial or failed runs; remove temporary exports afterward.

Until an official export is observed and parsed, report the Skill as `probe-only`, not as automatic sync.

The verified video-data path can now be collected and published with:

```powershell
python <skill>/scripts/collect_video_export.py --profile-dir <profile> --output-dir <system-temp>
python <skill>/scripts/publish_video_export.py --input <downloaded-csv> --vault-root <private-vault>
```

The Workbench-facing module entry points are:

```powershell
python <skill>/scripts/collect_creator_modules.py --profile-dir <profile> --output-dir <system-temp> --modules all
python <skill>/scripts/publish_creator_modules.py --input-dir <system-temp> --vault-root <private-vault>
```

The authorized account surface was re-verified on 2026-08-13. Follower, video, and image-text modules expose an official `下载表格` control and are production-ready. The live module exposes visible aggregate analytics but no export control, so it is stored only as a redacted `visible_snapshot`. The current account exposes no usable commerce metrics or export control; publish that state as `unavailable_on_account` rather than zero data.

## Output boundary

Publish aggregated creator analytics and video-level performance only. Exclude private messages, follower identities, commenter identities, login material, session-bearing URLs, and raw account identifiers.
