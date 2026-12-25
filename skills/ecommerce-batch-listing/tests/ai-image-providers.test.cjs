const test = require('node:test');
const assert = require('node:assert/strict');

const {
  generateWithProvider,
  testProviderConnection,
} = require('../dist-electron/electron/ai-image-providers');

// 1x1 合法 PNG
const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64',
);

test('OpenAI 协议：无参考图走 /images/generations，有参考图走 /images/edits multipart', async () => {
  const calls = [];
  const fetchMock = async (url, init) => {
    calls.push({ url, init });
    return {
      ok: true,
      status: 200,
      async json() {
        return { data: [{ b64_json: TINY_PNG.toString('base64') }] };
      },
    };
  };

  const res1 = await generateWithProvider(
    {
      provider: {
        protocol: 'openai',
        baseUrl: 'https://relay.example.com/v1',
        model: 'gpt-image-1',
        apiKey: 'sk-test-1',
      },
      prompt: '白色棚拍电商首图',
      aspectRatio: '1:1',
    },
    { fetch: fetchMock },
  );
  assert.equal(calls[0].url, 'https://relay.example.com/v1/images/generations');
  assert.equal(calls[0].init.headers.Authorization, 'Bearer sk-test-1');
  assert.deepEqual(res1.bytes, TINY_PNG);

  const res2 = await generateWithProvider(
    {
      provider: {
        protocol: 'openai',
        baseUrl: 'https://relay.example.com/v1',
        model: 'gpt-image-1',
        apiKey: 'sk-test-1',
      },
      prompt: '基于实拍图做卖点海报',
      aspectRatio: '3:4',
      referenceImages: [{ bytes: TINY_PNG, mimeType: 'image/png', name: 'ref.png' }],
    },
    { fetch: fetchMock },
  );
  assert.equal(calls[1].url, 'https://relay.example.com/v1/images/edits');
  assert.ok(calls[1].init.body instanceof FormData);
  assert.deepEqual(res2.bytes, TINY_PNG);
});

test('Gemini / Nano Banana 原生协议：携带参考图 inlineData 并解析返回图片', async () => {
  let capturedUrl = '';
  let capturedBody = null;
  const fetchMock = async (url, init) => {
    capturedUrl = url;
    capturedBody = JSON.parse(init.body);
    return {
      ok: true,
      status: 200,
      async json() {
        return {
          candidates: [
            {
              content: {
                parts: [
                  { inlineData: { mimeType: 'image/png', data: TINY_PNG.toString('base64') } },
                ],
              },
            },
          ],
        };
      },
    };
  };

  const res = await generateWithProvider(
    {
      provider: {
        protocol: 'gemini',
        baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
        model: 'gemini-2.5-flash-image-preview',
        apiKey: 'AIza-secret',
      },
      prompt: '生成高点击电商主图',
      aspectRatio: '1:1',
      referenceImages: [{ bytes: TINY_PNG, mimeType: 'image/png', name: 'ref.png' }],
    },
    { fetch: fetchMock },
  );
  assert.equal(
    capturedUrl,
    'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-image-preview:generateContent',
  );
  assert.equal(capturedBody.contents[0].parts.length, 2);
  assert.equal(capturedBody.contents[0].parts[1].inlineData.mimeType, 'image/png');
  assert.deepEqual(res.bytes, TINY_PNG);
});

test('火山引擎方舟即梦 Seedream 原生协议：支持参考图 dataUrl 并解析 b64_json', async () => {
  let capturedBody = null;
  const fetchMock = async (url, init) => {
    assert.equal(url, 'https://ark.cn-beijing.volces.com/api/v3/images/generations');
    assert.equal(init.headers.Authorization, 'Bearer ark-secret');
    capturedBody = JSON.parse(init.body);
    return {
      ok: true,
      status: 200,
      async json() {
        return { data: [{ b64_json: TINY_PNG.toString('base64') }] };
      },
    };
  };

  const res = await generateWithProvider(
    {
      provider: {
        protocol: 'volcengine',
        baseUrl: 'https://ark.cn-beijing.volces.com/api/v3',
        model: 'doubao-seedream-3-0-t2i-250415',
        apiKey: 'ark-secret',
      },
      prompt: '高端科技风主图',
      aspectRatio: '3:4',
      referenceImages: [{ bytes: TINY_PNG, mimeType: 'image/png', name: 'ref.png' }],
    },
    { fetch: fetchMock },
  );
  assert.equal(capturedBody.size, '900x1200');
  assert.ok(String(capturedBody.image || '').startsWith('data:image/png;base64,'));
  assert.deepEqual(res.bytes, TINY_PNG);
});

test('阿里云百炼通义万相 DashScope：提交异步任务 -> 轮询 -> 下载图片，且报错不泄露 API Key', async () => {
  let pollCount = 0;
  const fetchMock = async (url, init) => {
    if (url.endsWith('/services/aigc/text2image/image-synthesis')) {
      assert.equal(init.headers['X-DashScope-Async'], 'enable');
      return {
        ok: true,
        status: 200,
        async json() {
          return { output: { task_id: 'task-wanx-1', task_status: 'PENDING' } };
        },
      };
    }
    if (url.endsWith('/tasks/task-wanx-1')) {
      pollCount += 1;
      return {
        ok: true,
        status: 200,
        async json() {
          return pollCount < 2
            ? { output: { task_status: 'RUNNING' } }
            : {
                output: {
                  task_status: 'SUCCEEDED',
                  results: [{ url: 'https://cdn.aliyuncs.com/out.png' }],
                },
              };
        },
      };
    }
    if (url === 'https://cdn.aliyuncs.com/out.png') {
      return {
        ok: true,
        status: 200,
        headers: new Headers({ 'content-type': 'image/png' }),
        async arrayBuffer() {
          return TINY_PNG.buffer.slice(
            TINY_PNG.byteOffset,
            TINY_PNG.byteOffset + TINY_PNG.byteLength,
          );
        },
      };
    }
    throw new Error(`unexpected url ${url}`);
  };

  const res = await generateWithProvider(
    {
      provider: {
        protocol: 'dashscope',
        baseUrl: 'https://dashscope.aliyuncs.com/api/v1',
        model: 'wanx2.1-t2i-plus',
        apiKey: 'sk-dash-secret',
      },
      prompt: '极简电商主图',
      aspectRatio: '1:1',
    },
    { fetch: fetchMock, pollIntervalMs: 5 },
  );
  assert.equal(pollCount, 2);
  assert.deepEqual(res.bytes, TINY_PNG);

  // 401 鉴权失败：给出明确中文提示且绝不回显 API Key
  await assert.rejects(
    () =>
      testProviderConnection(
        {
          protocol: 'openai',
          baseUrl: 'https://relay.example.com/v1',
          model: 'gpt-image-1',
          apiKey: 'sk-DO-NOT-LEAK-THIS',
        },
        {
          fetch: async () => ({
            ok: false,
            status: 401,
            async text() {
              return 'Invalid API key sk-DO-NOT-LEAK-THIS';
            },
          }),
        },
      ),
    (err) => {
      assert.match(err.message, /API Key|鉴权|密钥/);
      assert.equal(err.message.includes('sk-DO-NOT-LEAK-THIS'), false);
      return true;
    },
  );
});
