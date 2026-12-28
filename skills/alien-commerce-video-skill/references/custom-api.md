# 自定义 API（v0.10 Beta）

用户可以自行选择任意公开、合法的视频 API 地址。这里只接受**真正的 API Base URL**，不是普通首页、登录页或无文档的网站。输入服务官网时，先读取该站公开开发文档确认 API 地址、协议、模型、尺寸、时长、参考图、状态、下载和费率。不猜接口、不转发其他服务商账号。无 API 则手工导入。

## 简单用法

用户可以直接告诉 Agent：
“我要用自己的视频生成服务，API Base URL 是 https://我的服务/v1，模型是xxx，兼容 OpenAI Videos，请根据该服务官方文档配置；Key 我自行设置，不要让我发到聊天里。先预检。”

从 examples/custom-openai.example.json、custom-h3.example.json、custom-json.example.json 三份**虚构示例**复制一份到用户制作项目的 provider.json。根据实际服务公开说明改 name、base_url、protocol、model、currency、durations、resolutions、audio、reference_mode；models_path 只有明确支持时才设。各示例域名 example.invalid 不是真实服务，不可联网测试。

- openai-video：POST /videos、GET /videos/{id}、GET /videos/{id}/content。JSON文本或单参考图 multipart input_reference；若服务不支持上传，改 none。不是各家自动完全兼容。
- h3-video：POST /v2/video_generation、GET /v2/query/video_generation/{id}，本通用预设仅文本；需多参考图时使用已有千里马专用接口或另行按该服务官方文档适配。
- custom-json：为非标准的异步 JSON 服务配置创建/查询端点、JSON字段映射、状态和结果 URL/同源内容路径。仅 Bearer 认证、相对路径，固定方法，不执行用户代码、不接受原样任意 headers。inline-json 仅在供应商明确支持内联 data URL 时使用，用户可配置每张图的键名。多阶段媒体上传、签名鉴权、自定义 SDK、WebSocket 等复杂接口仍须加专用适配器。

实际请求不会自动补全/改写剧情；程序只映射已审核卡片字段。尺寸、时长以用户核实的服务文档为准，不承诺任意模型或原生音色。

## 先离线预检

```text
python -B scripts/provider_gateway.py list
python -B scripts/custom_provider.py prepare --project <项目> --profile provider.json --card 03_shots/G01-v001.json
```

不联网、不读Key、不扣费。输出明确的域名、模型、大小、分段、素材哈希及待核价状态，不输出真实图像内容或 Key。其他服务的 API Key 绝不用于自定义地址。

## 自己配置专用Key

用户自行在服务商网站创建单独受限 Key，并在本地环境配置 ALIEN_CUSTOM_API_BASE（完整已确认 API Base URL，须与配置一致）和 ALIEN_CUSTOM_API_KEY（只属于该服务）。不要明文贴进聊天、配置文件或 GitHub。不自动读取其他供应商密钥。有域名和项目预算的真实授权才进行联网。

```text
python -B scripts/custom_provider.py inspect --project <项目> --profile provider.json --allow-read
```

若配置 models_path，仅只读 GET 模型列表，输出账号绑定指纹及 catalog_sha256；否则返回本地指纹，不宣称连通。真实当前报价由用户/Agent按官方价格、服务控制台或真实报价核实；无统一收费规范，不自行猜价。须保证服务商已设置专用Key的实际硬上限，否则只能离线/手工，不执行付费自动提交。

## 实际运行（实验性，必须真实批准）

用刚才取回的 account_binding（不是密钥，仍不公开）、实际价格及用户批准的单段/项目上限重新预检：

```text
python -B scripts/custom_provider.py prepare --project <项目> --profile provider.json --card 03_shots/G01-v001.json --quote <本段报价> --max-spend <单段上限> --project-cap <该服务项目上限> --account-binding <实际指纹>
```

如果指定了 models_path，还要追加 --catalog-sha256 <真实目录摘要>，真实提交也一样。明确显示发往哪个服务以及哪些素材；用户逐段授权后才运行：

```text
python -B scripts/custom_provider.py submit --project <项目> --profile provider.json --card 03_shots/G01-v001.json --quote <实际报价> --max-spend <单段上限> --project-cap <项目上限> --approve <实际摘要> --enable-paid --confirm-key-limit
```

有用户同意的参考图才加 --allow-media-upload。Key 仅用于该完整 HTTPS API Base；禁止用户名密码嵌入URL、重定向转发钥匙、IP/本地/非公开DNS。仅已确认合法存储域可单独配置 ALIEN_CUSTOM_STORAGE_HOSTS，从返回的外部结果URL无密钥下载。认证同源下载若302跳转，本通用实现安全停止，用户可手工下载或后续为已核实服务增加安全适配。自定义服务的 Key 额度确认由人负责，程序不假装已验证。配置、Key、报价、预算、素材或模型列表变更需重新预检及批准。项目内只预留最高额度，费用因服务而异，不自动释放；未知任务冻结，不再提交。跨服务/币种总账仍需人核对。

```text
python -B scripts/custom_provider.py fetch --project <项目> --profile provider.json --job G01-v001 --allow-read
```

查询必须对应真实任务；完成后下载到 04_clips，校验MP4和SHA；复用原有质检/合成。不得将程序下载通过当成画质通过。API接口、报价与成功回执需按每家官方文档和真实小样验收。
