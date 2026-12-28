# 外星人科普带货视频导演 Skill (`alien-commerce-video-skill`)

> **开源收录归属声明**：本技能收录自开源项目 **[dstmg/alien-commerce-video-skill](https://github.com/dstmg/alien-commerce-video-skill)**（原作者：**dstmg (电商腿毛哥)** · 协议：**[MIT](LICENSE)** · 同步基准提交：[`f83015c412`](https://github.com/dstmg/alien-commerce-video-skill/commit/f83015c412f296d7ebeaf859e650393425ffc8a5)），并完整保留原项目 [NOTICE.md](NOTICE.md)、[UPSTREAM_README.md](UPSTREAM_README.md) 及 `references/upstream/` 下的上游编剧归属（`37800556-boop/alien-story-skill` 与 `product-story-skill`），著作权归各原作者所有。

---

## 📌 核心业务备注（团队速查）

| 维度 | 备注说明 |
|---|---|
| **业务定位** | 把电商商品转化为 **「地球人生活痛点冲突 + 外星人降维科普视角 + 主角真实使用产品解决问题」** 的 30–60 秒剧情带货短视频（明确指定时也支持常规剧情带货） |
| **当前上游版本** | `v0.12 Beta`（已接入每日 GitHub Actions 自动追踪原作者更新） |
| **防翻车工作流** | **P0→P8 先剧本后资产**：强制先完成选题编剧与独立剧情门审查（`narrative_gate.py`），用户确认剧本后再锁角色/商品资产与分镜，拒绝一句提示词盲抽烧钱 |
| **支持视频模型路由** | 内置离线模型提示词路由库（`references/model-rules/` + `scripts/model_prompt.py`），覆盖 **阿里云百炼万相 3.0、可灵 3.0/4.0/4.5、Seedance 2.0、Vidu Q3、H3、WorkBuddy 原生 VideoGen** 及自定义 OpenAI Videos 兼容 API |
| **成本与安全红线** | 文本编剧与分镜策划 **0 额外 API 扣费**；未经用户明确确认预算上限与素材外发许可，**绝不自动调用付费视频生成接口、不上传商品原图、不捏造包装与功效** |
| **本地运行依赖** | 仅做剧本/分镜/模型提示词：Python 3.10+ 标准库即可；需执行视频抽帧质检、尾帧接力与横竖屏（`9:16` / `16:9`）成片合成（`media_flow.py`）时需本机安装 `ffmpeg` / `ffprobe` |

---

## 🚀 常用启动口令备注

### 1. 零成本 2 分钟文字预演（测试品类剧情与分镜，不调生图/视频接口）

```text
使用 $alien-commerce-video-skill，用我们的商品写一条 30 秒外星人科普带货短剧。
只做免费文字预演，输出完整故事、角色与商品素材清单、逐段镜头提示词草稿和剪辑清单。
不生成图片或视频，不联网提交素材。
```

### 2. 正式商品分步导演制作（先审故事，确认后再推进分镜与生成卡）

```text
使用 $alien-commerce-video-skill 帮我策划一条 60 秒外星人科普带货短剧。
我会提供商品实拍图与卖点资料，请先核对卖点证据并给出故事方案，不要急着生成视频。
等我确认剧本后，再输出角色/商品锁定清单、分镜时间线与对应模型的生成参数卡。
没有我的明确同意，不要消耗积分或外发素材。
```

### 3. 已有项目断点续做

```text
使用 $alien-commerce-video-skill，读取当前项目目录的 progress.md 继续下一步；不要跳过缺素材项与预算确认。
```

---

## 📦 安装方式

**macOS / Linux：**

```bash
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
mkdir -p ~/.agents/skills
cp -R cyz-skills/skills/alien-commerce-video-skill ~/.agents/skills/alien-commerce-video-skill
```

**Windows PowerShell：**

```powershell
git clone https://github.com/sjzdm5735-arch/cyz-skills.git
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse "cyz-skills/skills/alien-commerce-video-skill" "$HOME/.agents/skills/alien-commerce-video-skill"
```

> 若在 **WorkBuddy** 客户端按压缩包导入，也可直接前往原作者仓库下载对应版本包：[dstmg/alien-commerce-video-skill/downloads](https://github.com/dstmg/alien-commerce-video-skill/tree/main/downloads)。

---

## 🗂️ 目录结构与离线自检

- `SKILL.md`：P0–P8 导演制作主流程、模型路由与审批门总控规范
- `UPSTREAM_README.md` / `INSTALL.md` / `RELEASE-STATUS.md`：原作者完整说明、安装指引与验证边界记录
- `references/`：编剧方法（`story-first.md`）、视觉导演（`visual-directing.md`）、多模型规则库（`model-rules/`）、多渠道接口（`providers.md`、`custom-api.md`）及上游完整归档（`upstream/`）
- `scripts/`：剧情审查门（`narrative_gate.py`）、素材哈希绑定门（`binding_gate.py`）、模型提示词路由（`model_prompt.py`）、万相/自定义渠道网关（`wan.py`、`provider_gateway.py`）与本地音画质检合成（`media_flow.py`）
- `examples/`：虚构短剧案例、多模型同镜头 JSON 样例与进度模板

本地运行全部 12 套离线合成与门禁自测（需 `ffmpeg`）：

```bash
cd skills/alien-commerce-video-skill
# macOS 下指定真实临时目录以兼容 /var -> /private/var 软链路径校验
TMPDIR=/private/tmp python3 -B scripts/run_offline_tests.py
```

## 开源协议

[MIT](LICENSE)（第三方借鉴与上游编剧归属详见 [NOTICE.md](NOTICE.md)）
