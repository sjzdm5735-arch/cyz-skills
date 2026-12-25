const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const { Store } = require('../dist-electron/electron/store');
const {
  AiImageConfigService,
  validateImageProviderUrl,
} = require('../dist-electron/electron/ai-image-config');

const fakeEncrypt = async (plain) => Buffer.from(`enc:${plain}`, 'utf8').toString('base64');
const fakeDecrypt = (cipher) => {
  const text = Buffer.from(cipher, 'base64').toString('utf8');
  if (!text.startsWith('enc:')) throw new Error('decrypt failed');
  return text.slice(4);
};

test('validateImageProviderUrl 仅允许 HTTPS 或本机回环 HTTP，拒绝凭据和非法协议', () => {
  assert.equal(
    validateImageProviderUrl('https://api.example.com/v1/'),
    'https://api.example.com/v1',
  );
  assert.equal(validateImageProviderUrl('http://127.0.0.1:8080/v1/'), 'http://127.0.0.1:8080/v1');
  assert.throws(() => validateImageProviderUrl('http://api.example.com/v1'), /HTTPS/);
  assert.throws(
    () => validateImageProviderUrl('https://user:pass@api.example.com/v1'),
    /HTTPS|格式|凭据/,
  );
  assert.throws(() => validateImageProviderUrl('file:///etc/passwd'), /HTTPS|格式/);
});

test('AiImageConfigService 默认内置 4 套主流协议预设且保存时加密 Key、留空保留原密文', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'ai-img-cfg-'));
  const store = await Store.open(dir);
  try {
    const svc = new AiImageConfigService(store, fakeEncrypt, fakeDecrypt);
    const initial = await svc.getSettings();
    assert.equal(initial.presets.length, 4);
    assert.deepEqual(initial.presets.map((p) => p.protocol).sort(), [
      'dashscope',
      'gemini',
      'openai',
      'volcengine',
    ]);
    assert.ok(initial.presets.every((p) => p.keySaved === false));

    const saved = await svc.savePreset({
      id: initial.presets[0].id,
      name: '我的 Nano Banana 通道',
      protocol: 'gemini',
      baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
      model: 'gemini-2.5-flash-image-preview',
      concurrency: 3,
      apiKey: 'AIza-SUPER-SECRET-KEY',
      setActive: true,
    });
    assert.equal(saved.activeId, initial.presets[0].id);
    const updated = saved.presets.find((p) => p.id === initial.presets[0].id);
    assert.equal(updated.name, '我的 Nano Banana 通道');
    assert.equal(updated.keySaved, true);
    assert.equal(updated.concurrency, 3);
    // 绝不把明文 Key 暴露给渲染层
    assert.equal('apiKey' in updated, false);

    // 再次保存不填 apiKey，应保留原加密密钥
    const savedAgain = await svc.savePreset({
      id: initial.presets[0].id,
      name: '我的 Nano Banana 通道（改名）',
      protocol: 'gemini',
      baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
      model: 'gemini-2.5-flash-image-preview',
      concurrency: 2,
      apiKey: '',
    });
    assert.equal(savedAgain.presets.find((p) => p.id === initial.presets[0].id).keySaved, true);

    const creds = await svc.resolveCredentials(initial.presets[0].id);
    assert.equal(creds.apiKey, 'AIza-SUPER-SECRET-KEY');
    assert.equal(creds.protocol, 'gemini');

    // 新增自定义预设并删除后，activeId 自动回退
    const added = await svc.savePreset({
      name: '自建中转站',
      protocol: 'openai',
      baseUrl: 'https://relay.example.com/v1',
      model: 'gpt-image-1',
      concurrency: 2,
      apiKey: 'sk-custom-relay',
      setActive: true,
    });
    assert.equal(added.presets.length, 5);
    const customId = added.activeId;
    const afterDelete = await svc.deletePreset(customId);
    assert.equal(afterDelete.presets.length, 4);
    assert.notEqual(afterDelete.activeId, customId);
  } finally {
    store.close();
    await fs.rm(dir, { recursive: true, force: true });
  }
});
