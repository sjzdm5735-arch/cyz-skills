const test = require('node:test');
const assert = require('node:assert/strict');

const {
  planAiImageSlots,
  generatePlatformTitles,
} = require('../dist-electron/electron/ai-image-planner');

test('planAiImageSlots 支持一次性多选三平台并自动生成各平台合规标题与分镜', async () => {
  const multi = await planAiImageSlots({
    platforms: ['pdd', 'taobao', 'douyin'],
    productDescription: '999感冒灵颗粒，独立小袋冲剂，居家常备，解热镇痛',
    // 不手动指定 templateId，验证自动识别为 beauty_health
    mainCount: 7,
    detailCount: 12,
    taobaoExtras: { threeToFour: true, whiteBg: true, usp: false },
    useAiPlanner: false,
  });

  assert.equal(multi.resolvedTemplateId, 'beauty_health');
  assert.equal(multi.plans.length, 3);
  assert.deepEqual(
    multi.plans.map((p) => p.platform),
    ['pdd', 'taobao', 'douyin'],
  );
  for (const plan of multi.plans) {
    assert.ok(plan.title.length >= 4);
    assert.equal(plan.slots.filter((s) => s.group === 'main').length, 7);
    assert.equal(plan.slots.filter((s) => s.group === 'detail').length, 12);
    assert.match(plan.slots[0].prompt, /主体一致性锁定/);
  }
  assert.match(
    multi.plans.find((p) => p.platform === 'pdd').slots[0].prompt,
    /拼多多高点击爆款风格/,
  );
  assert.match(multi.plans.find((p) => p.platform === 'taobao').slots[0].prompt, /淘宝天猫旗舰/);
  assert.match(multi.plans.find((p) => p.platform === 'douyin').slots[0].prompt, /抖音信息流种草/);
  assert.ok(multi.plans.find((p) => p.platform === 'douyin').shortTitle.length > 0);

  const aiTitles = await generatePlatformTitles(
    {
      platforms: ['pdd', 'douyin'],
      productDescription: '316不锈钢智能显温保温杯，24小时锁温',
    },
    {
      complete: async () => ({
        message: {
          role: 'assistant',
          content: JSON.stringify({
            pdd: { title: '316不锈钢智能显温保温杯男女大容量便携水杯' },
            douyin: {
              title: '母婴级316保温杯轻触显温车载办公水杯',
              shortTitle: '316智能显温保温杯',
            },
          }),
        },
      }),
    },
  );
  assert.equal(aiTitles.usedAi, true);
  assert.equal(aiTitles.titles.pdd.title, '316不锈钢智能显温保温杯男女大容量便携水杯');
  assert.equal(aiTitles.titles.douyin.shortTitle, '316智能显温保温杯');
});

test('planAiImageSlots 按三平台规则生成对应尺寸与淘宝专属图位', async () => {
  const taobao = await planAiImageSlots({
    platform: 'taobao',
    title: '静音深层筋膜枪',
    category: '运动按摩器材',
    audience: '健身办公人群',
    sellingPoints: ['12mm深层振幅', '38dB超静音', '30天长续航'],
    style: 'ecommerce',
    renderText: true,
    heroBadge: '38dB轻音',
    promoTag: '工厂直发',
    mainCount: 5,
    detailCount: 4,
    taobaoExtras: { threeToFour: true, whiteBg: true, usp: true },
    useAiPlanner: false,
  });

  assert.equal(taobao.usedAi, false);
  const mains = taobao.slots.filter((s) => s.group === 'main');
  const details = taobao.slots.filter((s) => s.group === 'detail');
  const extras = taobao.slots.filter((s) => ['threeToFour', 'whiteBg', 'usp'].includes(s.group));
  assert.equal(mains.length, 5);
  assert.equal(details.length, 4);
  assert.equal(extras.length, 3);
  assert.ok(
    mains.every((m) => m.aspectRatio === '1:1' && m.targetWidth === 800 && m.targetHeight === 800),
  );
  assert.ok(details.every((d) => d.targetWidth === 790));
  assert.equal(extras.find((e) => e.group === 'whiteBg').copyText, '');
});

test('planAiImageSlots 文本大模型失败或返回非法 JSON 时安全降级到内置模板', async () => {
  const res = await planAiImageSlots(
    {
      platform: 'pdd',
      title: '316保温杯',
      sellingPoints: ['316内胆', '24小时保温'],
      style: 'minimal',
      renderText: false,
      mainCount: 3,
      detailCount: 2,
      useAiPlanner: true,
    },
    {
      complete: async () => ({ message: { role: 'assistant', content: 'not valid json' } }),
    },
  );
  assert.equal(res.usedAi, false);
  assert.equal(res.slots.length, 5);
  assert.ok(res.slots.every((s) => s.copyText === ''));
});
