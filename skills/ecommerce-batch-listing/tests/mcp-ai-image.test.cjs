const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const { Store } = require('../dist-electron/electron/store');
const { AiImageConfigService } = require('../dist-electron/electron/ai-image-config');
const { AiImageService } = require('../dist-electron/electron/ai-image-service');
const { LocalMcpServer } = require('../dist-electron/electron/mcp-server');

function makeFakePng(width, height) {
  const buf = Buffer.alloc(64);
  Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]).copy(buf, 0);
  buf.writeUInt32BE(13, 8);
  buf.write('IHDR', 12, 'ascii');
  buf.writeUInt32BE(width, 16);
  buf.writeUInt32BE(height, 20);
  buf[24] = 8;
  buf[25] = 2;
  return buf;
}

const fakeEncrypt = async (s) => Buffer.from(s, 'utf8').toString('base64');
const fakeDecrypt = (s) => Buffer.from(s, 'base64').toString('utf8');

async function rpcCall(url, token, method, params = {}) {
  const resp = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
  });
  assert.equal(resp.status, 200);
  const body = await resp.json();
  assert.equal(body.error, undefined, `unexpected rpc error: ${JSON.stringify(body.error)}`);
  return body.result;
}

function parseToolPayload(result) {
  assert.equal(result.isError, undefined, `tool returned error: ${JSON.stringify(result)}`);
  return JSON.parse(result.content[0].text);
}

test('MCP 服务器暴露 6 个 AI 生图工具并跑通「导入参考图 → 自动识别模板策划 → 生图 → 落库」全流程', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'mcp-ai-img-'));
  const assetsDir = path.join(dir, 'assets');
  const refFile = path.join(dir, 'sample-ref.png');
  await fs.writeFile(refFile, makeFakePng(800, 800));

  const store = await Store.open(dir);
  let storedMcpConfig;
  const aiConfig = new AiImageConfigService(store, fakeEncrypt, fakeDecrypt);
  const initialSettings = await aiConfig.getSettings();
  await aiConfig.savePreset({
    ...initialSettings.presets[0],
    apiKey: 'AIza-MCP-SECRET-KEY',
    setActive: true,
  });

  const aiService = new AiImageService(store, aiConfig, () => assetsDir, {
    providerDeps: {
      fetch: async () => ({
        ok: true,
        status: 200,
        async json() {
          return {
            candidates: [
              {
                content: {
                  parts: [
                    {
                      inlineData: {
                        mimeType: 'image/png',
                        data: makeFakePng(800, 800).toString('base64'),
                      },
                    },
                  ],
                },
              },
            ],
          };
        },
      }),
    },
    imageProcessor: {
      fitToDimensions(_bytes, w, h) {
        return makeFakePng(w, h);
      },
    },
  });

  const server = new LocalMcpServer({
    version: '0.1.70-test',
    templatesDir: dir,
    loadConfig: () => storedMcpConfig,
    saveConfig: (c) => {
      storedMcpConfig = c;
    },
    browserConnection: async () => ({
      state: 'ready',
      message: 'ok',
      httpAddress: 'http://127.0.0.1:54345',
      wsAddress: 'ws://127.0.0.1:54345',
    }),
    isRunnerActive: () => false,
    listShops: () => [],
    listProducts: () => store.all('products'),
    listTasks: () => [],
    importPaths: async () => ({ products: [], warnings: [], saved: false }),
    upsertProduct: async () => {
      throw new Error('unused');
    },
    prepareAndRunDrafts: async () => ({ taskIds: [], tasks: [] }),
    readShopListings: async () => ({
      shopId: '',
      shopName: '',
      status: 'idle',
      message: '',
      goods: [],
      completeList: false,
      completed: 0,
      total: 0,
    }),
    readShopListingDetail: async () => {
      throw new Error('unused');
    },
    importShopListingsToLibrary: async () => {
      throw new Error('unused');
    },
    stopTasks: async () => {},
    aiImage: {
      getConfig: () => aiConfig.getSettings(),
      importRefPaths: (paths) => aiService.importImageFiles(paths),
      generateTitles: (input) => aiService.generateTitles(input),
      planSlots: (input) => aiService.planSlots(input),
      generateSlot: (input) => aiService.generateSlot(input),
      generateBatch: (input) => aiService.generateBatch(input),
      previewAsset: (assetId) => aiService.previewAsset(assetId),
      assetFilePath: (assetId) => aiService.assetFilePath(assetId),
      commitProduct: (input) => aiService.commitProduct(input),
    },
  });

  try {
    const port = 29000 + Math.floor(Math.random() * 10000);
    const status = await server.update({ enabled: true, port });
    assert.equal(status.running, true);

    // 1. tools/list 包含全部 6 个 AI 生图工具
    const toolsList = await rpcCall(status.url, status.token, 'tools/list');
    const names = new Set(toolsList.tools.map((t) => t.name));
    for (const expected of [
      'ai_image_list_providers',
      'ai_image_import_references',
      'ai_image_generate_titles',
      'ai_image_plan_slots',
      'ai_image_generate_slot',
      'ai_image_generate_batch',
      'ai_image_preview_asset',
      'ai_image_commit_product',
    ]) {
      assert.ok(names.has(expected), `missing MCP tool: ${expected}`);
    }

    // 2. ai_image_list_providers 绝不泄露明文 Key
    const providersRes = parseToolPayload(
      await rpcCall(status.url, status.token, 'tools/call', {
        name: 'ai_image_list_providers',
        arguments: {},
      }),
    );
    assert.equal(providersRes.presets.length, 4);
    assert.equal(providersRes.presets[0].keySaved, true);
    assert.equal(JSON.stringify(providersRes).includes('AIza-MCP-SECRET-KEY'), false);

    // 3. 导入本地参考图
    const refRes = parseToolPayload(
      await rpcCall(status.url, status.token, 'tools/call', {
        name: 'ai_image_import_references',
        arguments: { paths: [refFile] },
      }),
    );
    assert.equal(refRes.assets.length, 1);
    const refAssetId = refRes.assets[0].id;

    // 4. 自动识别品类模板并生成多平台标题与分镜
    const planRes = parseToolPayload(
      await rpcCall(status.url, status.token, 'tools/call', {
        name: 'ai_image_plan_slots',
        arguments: {
          platforms: ['pdd', 'taobao'],
          productDescription: '999感冒灵颗粒，独立小袋冲剂，居家常备',
          mainCount: 2,
          detailCount: 1,
        },
      }),
    );
    assert.equal(planRes.resolvedTemplateId, 'beauty_health');
    assert.equal(planRes.plans.length, 2);
    const pddPlan = planRes.plans.find((p) => p.platform === 'pdd');
    const firstSlot = pddPlan.slots[0];

    // 5. 批量并发生成全部图位，并检查 filePath 与 commitSlots
    const batchRes = parseToolPayload(
      await rpcCall(status.url, status.token, 'tools/call', {
        name: 'ai_image_generate_batch',
        arguments: {
          platform: 'pdd',
          slots: pddPlan.slots,
          referenceAssetIds: [refAssetId],
        },
      }),
    );
    assert.equal(batchRes.succeeded, pddPlan.slots.length);
    assert.equal(batchRes.failed, 0);
    assert.equal(batchRes.commitSlots.length, pddPlan.slots.length);
    assert.ok(batchRes.results[0].asset.filePath.includes(batchRes.results[0].asset.id));

    // 5.5 预览单张生成图：返回 MCP 原生 image 内容块供多模态 Agent 自检
    const previewRpc = await rpcCall(status.url, status.token, 'tools/call', {
      name: 'ai_image_preview_asset',
      arguments: { assetId: batchRes.results[0].asset.id },
    });
    assert.equal(previewRpc.isError, undefined);
    const imgBlock = previewRpc.content.find((c) => c.type === 'image');
    assert.ok(imgBlock, 'preview must include MCP image content block');
    assert.ok(imgBlock.data.length > 20);
    assert.match(imgBlock.mimeType, /^image\/(png|jpeg)$/);

    // 5.8 也验证单张生成接口返回 filePath
    const genRes = parseToolPayload(
      await rpcCall(status.url, status.token, 'tools/call', {
        name: 'ai_image_generate_slot',
        arguments: {
          platform: 'pdd',
          slot: firstSlot,
          referenceAssetIds: [refAssetId],
        },
      }),
    );
    assert.equal(genRes.asset.width, 800);
    assert.equal(genRes.asset.height, 800);
    assert.ok(genRes.asset.filePath.includes(genRes.asset.id));

    // 6. 确认落库生成标准商品资料，并可被 list_products 查到
    const commitRes = parseToolPayload(
      await rpcCall(status.url, status.token, 'tools/call', {
        name: 'ai_image_commit_product',
        arguments: {
          platform: 'pdd',
          productInfo: {
            code: 'MCP-AI-999',
            title: pddPlan.title,
            category: '医药保健',
            spec: '9袋/盒',
            groupPrice: '19.9',
            singlePrice: '25.9',
            stock: '200',
          },
          slots: batchRes.commitSlots,
        },
      }),
    );
    assert.equal(commitRes.summary.code, 'MCP-AI-999');
    assert.equal(commitRes.summary.mainImageCount, 2);
    assert.equal(commitRes.summary.detailImageCount, 1);

    const listed = parseToolPayload(
      await rpcCall(status.url, status.token, 'tools/call', {
        name: 'list_products',
        arguments: { query: 'MCP-AI-999' },
      }),
    );
    assert.equal(listed.total, 1);
    assert.equal(listed.products[0].mainImageCount, 2);
  } finally {
    await server.stop();
    store.close();
    await fs.rm(dir, { recursive: true, force: true });
  }
});
