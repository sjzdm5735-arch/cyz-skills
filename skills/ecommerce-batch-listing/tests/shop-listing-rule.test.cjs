const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');

const {
  normalizeShopListingRule,
  describeShopListingRule,
  adjustPriceByRule,
  applyTitleRule,
  applyMainImageOrder,
  applyShopListingRule,
} = require('../dist-electron/src/shop-listing-rule');
const { problems } = require('../dist-electron/src/domain');
const { Store } = require('../dist-electron/electron/store');
const { ShopService } = require('../dist-electron/electron/shop-service');
const { prepareTasks } = require('../dist-electron/electron/task-runner');

test('adjustPriceByRule 正确计算百分比涨跌、固定加减与尾数规则，且拦截非正价格', () => {
  assert.equal(adjustPriceByRule('200', { priceMode: 'percent', priceValue: 10 }), '220');
  assert.equal(
    adjustPriceByRule('199', { priceMode: 'percent', priceValue: 5, priceEnding: '.9' }),
    '208.9',
  );
  assert.equal(
    adjustPriceByRule('199', { priceMode: 'fixed', priceValue: 12.5, priceEnding: 'int' }),
    '212',
  );
  assert.equal(
    adjustPriceByRule('100', { priceMode: 'fixed', priceValue: -10, priceEnding: '.99' }),
    '90.99',
  );
  assert.throws(
    () => adjustPriceByRule('10', { priceMode: 'fixed', priceValue: -10 }),
    /小于等于 0/,
  );
});

test('applyTitleRule 添加前后缀不重复且严格控制在 60 字符权重以内', () => {
  const res = applyTitleRule('儿童折叠泡澡桶家用婴儿游泳桶', '【热销】', '包邮');
  assert.equal(res, '【热销】儿童折叠泡澡桶家用婴儿游泳桶包邮');

  // 重复前后缀不叠加
  assert.equal(applyTitleRule('【热销】泡澡桶包邮', '【热销】', '包邮'), '【热销】泡澡桶包邮');

  // 超长标题安全截断中间正文，保留前后缀且总权重 <= 60
  const longTitle = '加厚防滑儿童泡澡桶折叠大人全身浴缸成人洗澡桶家用双人坐浴盆沐浴';
  const fitted = applyTitleRule(longTitle, '【爆款】', '现货');
  const weight = [...fitted].reduce((n, c) => n + (c.charCodeAt(0) > 127 ? 2 : 1), 0);
  assert.ok(weight <= 60, `标题权重应 <= 60，实际 ${weight}`);
  assert.ok(fitted.startsWith('【爆款】'));
  assert.ok(fitted.endsWith('现货'));
});

test('applyMainImageOrder 按店铺种子确定性重排主图，不同店铺首图/顺序差异化', () => {
  const imgs = ['m1.jpg', 'm2.jpg', 'm3.jpg', 'm4.jpg'];
  assert.deepEqual(applyMainImageOrder(imgs, 'keep', 'shop-a:P1'), imgs);

  const rotated = applyMainImageOrder(imgs, 'rotate', 'shop-a:P1');
  assert.equal(rotated.length, 4);
  assert.notEqual(rotated[0], 'm1.jpg', 'rotate 模式下首图必须与原图不同');
  assert.deepEqual([...rotated].sort(), [...imgs].sort());

  const rest = applyMainImageOrder(imgs, 'shuffle_rest', 'shop-a:P1');
  assert.equal(rest[0], 'm1.jpg', 'shuffle_rest 模式应保持首图不变');
  assert.deepEqual([...rest].sort(), [...imgs].sort());

  const allA = applyMainImageOrder(imgs, 'shuffle_all', 'shop-a:P1');
  const allA2 = applyMainImageOrder(imgs, 'shuffle_all', 'shop-a:P1');
  assert.deepEqual(allA, allA2, '同一店铺同一商品顺序应可复现');
  assert.notDeepEqual(allA, imgs, 'shuffle_all 不应与原顺序完全相同');
});

test('applyShopListingRule 不修改原商品资料，且产出通过 problems 校验的差异化快照', () => {
  const product = {
    id: 'p-1',
    code: 'C001',
    outerId: 'OUT001',
    title: '儿童折叠泡澡桶家用沐浴桶',
    category: '家居 > 泡澡桶',
    brand: 'Mandla',
    material: 'PP',
    audience: '儿童',
    foldable: '是',
    reference: '299',
    skuCode: 'S001',
    discount: '',
    shipping: '48小时',
    freight: '默认模板',
    expectedShop: '',
    demo: false,
    source: 'manual',
    templateFormat: 'v2',
    skus: [
      { spec: '熊猫款', group: '199', single: '200', stock: '50', code: 'SKU01', image: '' },
      { spec: '草莓款', group: '205', single: '210', stock: '30', code: 'SKU02', image: '' },
    ],
    main: ['m1.jpg', 'm2.jpg', 'm3.jpg'],
    detail: ['d1.jpg'],
    images: {
      'm1.jpg': { id: 'f1', name: 'm1.jpg', width: 800, height: 800, bytes: 1024, hash: 'h1' },
      'm2.jpg': { id: 'f2', name: 'm2.jpg', width: 800, height: 800, bytes: 1024, hash: 'h2' },
      'm3.jpg': { id: 'f3', name: 'm3.jpg', width: 800, height: 800, bytes: 1024, hash: 'h3' },
      'd1.jpg': { id: 'f4', name: 'd1.jpg', width: 800, height: 800, bytes: 1024, hash: 'h4' },
    },
  };
  const originalJson = JSON.stringify(product);

  const shop = {
    id: 'shop-b2',
    name: '二号分店',
    listingRule: {
      priceMode: 'percent',
      priceValue: 10,
      priceEnding: '.9',
      mainImageOrder: 'rotate',
      skuCodePrefix: 'B2-',
      titlePrefix: '【优选】',
    },
  };

  const { product: next, summary } = applyShopListingRule(product, shop, 'pdd');
  // 原商品绝不被修改
  assert.equal(JSON.stringify(product), originalJson);
  assert.equal(problems(next, 'pdd').length, 0, '套用规则后的快照必须通过业务校验');
  assert.equal(next.title, '【优选】儿童折叠泡澡桶家用沐浴桶');
  assert.equal(next.skus[0].group, '218.9');
  assert.equal(next.skus[0].single, '220.9');
  assert.equal(next.skus[0].code, 'B2-SKU01');
  assert.equal(next.skuCode, 'B2-S001');
  assert.equal(next.outerId, 'B2-OUT001');
  assert.notEqual(next.main[0], 'm1.jpg');
  assert.match(summary, /\+10%/);
  assert.match(summary, /\.9/);
  assert.match(summary, /B2-/);
});

test('ShopService 持久化 listingRule 且 prepareTasks 自动把差异化规则写入任务快照', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'shop-listing-rule-'));
  const store = await Store.open(dir);
  const service = new ShopService(
    store,
    async (pw) => Buffer.from(pw).toString('base64'),
    () => false,
  );
  try {
    const shop = await service.save({
      name: '差异化分店',
      account: 'diff:01',
      password: 'secret',
      platform: 'pdd',
      listingRule: {
        priceMode: 'fixed',
        priceValue: 15,
        priceEnding: '.8',
        mainImageOrder: 'shuffle_all',
        skuCodePrefix: 'D1-',
        titleSuffix: '热卖',
      },
    });
    assert.deepEqual(shop.listingRule, {
      priceMode: 'fixed',
      priceValue: 15,
      priceEnding: '.8',
      mainImageOrder: 'shuffle_all',
      skuCodePrefix: 'D1-',
      titleSuffix: '热卖',
    });
    assert.ok(describeShopListingRule(shop.listingRule).includes('+15'));

    const product = {
      id: 'p-1',
      code: 'C100',
      title: '儿童折叠泡澡桶',
      category: '家居 > 泡澡桶',
      brand: 'Mandla',
      material: 'PP',
      audience: '儿童',
      foldable: '是',
      reference: '299',
      skuCode: 'C100',
      discount: '',
      shipping: '48小时',
      freight: '默认模板',
      expectedShop: '',
      demo: false,
      source: 'manual',
      templateFormat: 'v2',
      skus: [{ spec: '标准', group: '100', single: '120', stock: '10', code: 'S1', image: '' }],
      main: ['a.jpg', 'b.jpg', 'c.jpg'],
      detail: ['d.jpg'],
      images: {
        'a.jpg': { id: 'f1', name: 'a.jpg', width: 800, height: 800, bytes: 1024, hash: 'h1' },
        'b.jpg': { id: 'f2', name: 'b.jpg', width: 800, height: 800, bytes: 1024, hash: 'h2' },
        'c.jpg': { id: 'f3', name: 'c.jpg', width: 800, height: 800, bytes: 1024, hash: 'h3' },
        'd.jpg': { id: 'f4', name: 'd.jpg', width: 800, height: 800, bytes: 1024, hash: 'h4' },
      },
    };
    store.saveProducts([product]);

    const [taskId] = prepareTasks(store, { shopId: shop.id, productIds: [product.id] });
    const task = store.all('tasks').find((t) => t.id === taskId);
    assert.equal(task.title, '儿童折叠泡澡桶热卖');
    assert.equal(task.productSnapshot.skus[0].group, '115.8');
    assert.equal(task.productSnapshot.skus[0].single, '135.8');
    assert.equal(task.productSnapshot.skus[0].code, 'D1-S1');
    assert.notDeepEqual(task.productSnapshot.main, ['a.jpg', 'b.jpg', 'c.jpg']);
    // 资料库原商品保持未改
    const savedProd = store.all('products').find((p) => p.id === product.id);
    assert.equal(savedProd.title, '儿童折叠泡澡桶');
    assert.equal(savedProd.skus[0].group, '100');

    // normalizeShopListingRule 对空规则返回 undefined
    assert.equal(
      normalizeShopListingRule({ priceMode: 'none', mainImageOrder: 'keep' }),
      undefined,
    );
  } finally {
    store.close();
    await fs.rm(dir, { recursive: true, force: true });
  }
});

test('prepareTasks 支持多店同时上新时按次传入 listingRule 覆盖店铺配置（含传 null 禁用）', async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'shop-per-run-rule-'));
  const store = await Store.open(dir);
  const service = new ShopService(
    store,
    async (pw) => Buffer.from(pw).toString('base64'),
    () => false,
  );
  try {
    const shopA = await service.save({
      name: '主力店铺',
      account: 'run:a',
      password: 'secret',
      platform: 'pdd',
    });
    const shopB = await service.save({
      name: '二号分店',
      account: 'run:b',
      password: 'secret',
      platform: 'pdd',
    });
    const product = {
      id: 'p-multi',
      code: 'M200',
      title: '便携静音筋膜枪',
      category: '运动 > 按摩',
      brand: '无品牌',
      material: 'ABS',
      audience: '通用',
      foldable: '否',
      reference: '299',
      skuCode: 'M200',
      discount: '',
      shipping: '48小时',
      freight: '默认模板',
      expectedShop: '',
      demo: false,
      source: 'manual',
      templateFormat: 'v2',
      skus: [{ spec: '标准', group: '100', single: '120', stock: '10', code: 'S1', image: '' }],
      main: ['a.jpg', 'b.jpg', 'c.jpg'],
      detail: ['d.jpg'],
      images: {
        'a.jpg': { id: 'f1', name: 'a.jpg', width: 800, height: 800, bytes: 1024, hash: 'h1' },
        'b.jpg': { id: 'f2', name: 'b.jpg', width: 800, height: 800, bytes: 1024, hash: 'h2' },
        'c.jpg': { id: 'f3', name: 'c.jpg', width: 800, height: 800, bytes: 1024, hash: 'h3' },
        'd.jpg': { id: 'f4', name: 'd.jpg', width: 800, height: 800, bytes: 1024, hash: 'h4' },
      },
    };
    store.saveProducts([product]);

    // 店铺 A 按原资料（listingRule: null）
    const [taskIdA] = prepareTasks(store, {
      shopId: shopA.id,
      productIds: [product.id],
      listingRule: null,
    });
    // 店铺 B 本次临时传入防同质化规则（无需写进店铺资料）
    const [taskIdB] = prepareTasks(store, {
      shopId: shopB.id,
      productIds: [product.id],
      listingRule: {
        priceMode: 'percent',
        priceValue: 10,
        priceEnding: '.9',
        mainImageOrder: 'rotate',
        skuCodePrefix: 'S2-',
        titlePrefix: '【热销】',
      },
    });

    const taskA = store.all('tasks').find((t) => t.id === taskIdA);
    const taskB = store.all('tasks').find((t) => t.id === taskIdB);
    assert.equal(taskA.title, '便携静音筋膜枪');
    assert.equal(taskA.productSnapshot.skus[0].group, '100');
    assert.deepEqual(taskA.productSnapshot.main, ['a.jpg', 'b.jpg', 'c.jpg']);
    assert.equal(taskA.listingRule, undefined);

    assert.equal(taskB.title, '【热销】便携静音筋膜枪');
    assert.equal(taskB.productSnapshot.skus[0].group, '110.9');
    assert.equal(taskB.productSnapshot.skus[0].code, 'S2-S1');
    assert.notEqual(taskB.productSnapshot.main[0], 'a.jpg');
    assert.equal(taskB.listingRule.skuCodePrefix, 'S2-');
    // 店铺 B 自身配置仍保持干净，未写入 listingRule
    const latestShopB = store.all('shops').find((s) => s.id === shopB.id);
    assert.equal(latestShopB.listingRule, undefined);
  } finally {
    store.close();
    await fs.rm(dir, { recursive: true, force: true });
  }
});
