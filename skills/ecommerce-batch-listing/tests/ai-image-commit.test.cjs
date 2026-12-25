const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const { Store } = require('../dist-electron/electron/store');
const { AiImageConfigService } = require('../dist-electron/electron/ai-image-config');
const { AiImageService } = require('../dist-electron/electron/ai-image-service');
const { saveImageBytes } = require('../dist-electron/electron/importer');
const { newProduct, TAOBAO_TEMPLATE_FORMAT } = require('../dist-electron/src/domain');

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

test('AiImageService.commitProduct 支持更新已有商品图片（保留原 SKU 与采集来源）以及新建淘宝商品', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'ai-img-commit-'));
  const assetsDir = path.join(dir, 'assets');
  const store = await Store.open(dir);
  try {
    const cfg = new AiImageConfigService(store, fakeEncrypt, fakeDecrypt);
    const svc = new AiImageService(store, cfg, () => assetsDir);

    const a1 = await saveImageBytes(makeFakePng(800, 800), 'ai-main-1.png', assetsDir);
    const a2 = await saveImageBytes(makeFakePng(750, 1000), 'ai-detail-1.png', assetsDir);
    const a3 = await saveImageBytes(makeFakePng(900, 1200), 'ai-tb-34.png', assetsDir);
    store.saveAssets([a1, a2, a3]);

    // 1. 先存一条已有拼多多商品
    const existing = newProduct();
    existing.code = 'EXIST-001';
    existing.title = '旧款筋膜枪';
    existing.category = '运动按摩器材';
    existing.brand = '无品牌';
    existing.freight = '包邮模板';
    existing.shipping = '48小时内发货';
    existing.skus = [{ spec: '黑色', group: '129', single: '139', stock: '100' }];
    existing.collectionSource = { shopId: 'shop-1', goodsId: '998877' };
    existing.savedAt = new Date().toISOString();
    store.saveProducts([existing]);

    const updated = svc.commitProduct({
      platform: 'pdd',
      existingProductId: existing.id,
      replaceExistingImages: true,
      productInfo: { title: '新款静音筋膜枪' },
      slots: [
        { group: 'main', assetId: a1.id },
        { group: 'detail', assetId: a2.id },
      ],
    });
    assert.equal(updated.product.id, existing.id);
    assert.equal(updated.product.code, 'EXIST-001');
    assert.deepEqual(updated.product.collectionSource, { shopId: 'shop-1', goodsId: '998877' });
    assert.equal(updated.product.skus.length, 1);
    assert.equal(updated.product.main.length, 1);
    assert.equal(updated.product.detail.length, 1);
    assert.equal(updated.product.images[updated.product.main[0]].id, a1.id);

    // 2. 新建淘宝商品并写入专属 3:4 图位
    const created = svc.commitProduct({
      platform: 'taobao',
      productInfo: {
        code: 'TB-AI-001',
        title: '淘宝新款保温杯',
        category: '水具茶具',
        spec: '雾凇白',
        groupPrice: '69',
        singlePrice: '79',
        stock: '200',
      },
      slots: [
        { group: 'main', assetId: a1.id },
        { group: 'threeToFour', assetId: a3.id },
        { group: 'detail', assetId: a2.id },
      ],
    });
    assert.equal(created.product.templateFormat, TAOBAO_TEMPLATE_FORMAT);
    assert.equal(created.product.code, 'TB-AI-001');
    assert.equal(created.product.main.length, 1);
    assert.equal(created.product.threeToFour.length, 1);
    assert.equal(created.product.detail.length, 1);
    assert.ok(Array.isArray(created.issues));
  } finally {
    store.close();
    await fs.rm(dir, { recursive: true, force: true });
  }
});
