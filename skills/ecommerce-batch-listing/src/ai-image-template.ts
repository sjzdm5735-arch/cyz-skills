import type { AiImageResolvedTemplateId } from './types';

export const AI_IMAGE_TEMPLATE_LABELS: Record<AiImageResolvedTemplateId, string> = {
  general: '通用爆款套图',
  home: '家居日用 / 百货厨具',
  electronics: '3C 数码 / 智能家电',
  beauty_health: '美妆护肤 / 医药保健',
  apparel: '服饰鞋包 / 时尚配饰',
  food: '食品零食 / 冲饮生鲜',
};

const TEMPLATE_KEYWORDS: { id: Exclude<AiImageResolvedTemplateId, 'general'>; pattern: RegExp }[] =
  [
    {
      id: 'beauty_health',
      pattern:
        /感冒|颗粒|胶囊|药片|片剂|冲剂|口服液|糖浆|止咳|退烧|消炎|创可贴|体温计|血压计|雾化|医药|药品|保健|维生素|维C|益生菌|钙片|褪黑素|阿胶|枸杞|护眼|滴眼液|面膜|精华|面霜|乳液|爽肤水|洗面奶|洁面|卸妆|防晒|口红|粉底|气垫|眼影|彩妆|护肤|护手霜|身体乳|洗发水|护发素|沐浴露|牙膏|漱口水|香薰|香水/,
    },
    {
      id: 'electronics',
      pattern:
        /筋膜枪|耳机|蓝牙|充电宝|充电器|数据线|快充|Type-C|手机壳|钢化膜|键盘|鼠标|音箱|音响|相机|投影仪|显示器|路由器|智能手表|手环|台灯|吹风机|剃须刀|电动牙刷|吸尘器|扫地机|除螨仪|加湿器|空气净化|电饭煲|空气炸锅|破壁机|咖啡机|电风扇|电吹风|无刷电机|电机|续航|数码|家电|电脑|平板|麦克风|三脚架|电动/,
    },
    {
      id: 'food',
      pattern:
        /零食|坚果|牛肉干|猪肉脯|饼干|薯片|巧克力|糖果|蛋糕|面包|吐司|咖啡|冻干|奶茶|茶叶|绿茶|红茶|普洱|乌龙|花茶|蜂蜜|果汁|饮料|牛奶|酸奶|麦片|燕麦|螺蛳粉|方便面|拉面|自热|火锅底料|调味|酱油|蚝油|辣椒酱|生鲜|水果|大米|面粉|食用油|冲饮|代餐|红枣|核桃|腊肉|香肠|卤味|鸭脖|鸡爪|海苔|果干/,
    },
    {
      id: 'apparel',
      pattern:
        /衣服|上衣|T恤|短袖|长袖|衬衫|卫衣|毛衣|针织衫|外套|夹克|冲锋衣|羽绒服|棉服|大衣|风衣|西装|连衣裙|半身裙|裙子|牛仔裤|休闲裤|运动裤|打底裤|内衣|文胸|内裤|袜子|鞋子|运动鞋|跑鞋|板鞋|皮鞋|马丁靴|靴子|凉鞋|拖鞋|手提包|单肩包|斜挎包|双肩包|背包|钱包|帽子|围巾|丝巾|墨镜|太阳镜|眼镜|项链|耳环|手链|戒指|饰品|面料|纯棉|真丝|真皮|羊绒/,
    },
    {
      id: 'home',
      pattern:
        /保温杯|水杯|玻璃杯|马克杯|茶具|炒锅|不粘锅|汤锅|平底锅|菜刀|砧板|餐具|碗筷|保鲜盒|收纳箱|收纳盒|收纳架|置物架|衣架|垃圾桶|垃圾袋|拖把|扫把|抹布|海绵擦|洗衣液|洗衣凝珠|洗洁精|柔顺剂|纸巾|抽纸|湿巾|卷纸|毛巾|浴巾|四件套|枕头|被子|床垫|地毯|窗帘|桌布|椅子|凳子|书桌|花瓶|雨伞|晴雨伞|行李箱|拉杆箱|轮胎|车载|汽车|脚垫|坐垫|猫砂|猫粮|狗粮|宠物/,
    },
  ];

/** 根据产品说明/标题自动识别最匹配的内置电商套图模板；未命中特定品类时回落到通用爆款套图。 */
export function detectAiImageTemplate(text: string): AiImageResolvedTemplateId {
  const normalized = String(text || '').trim();
  if (!normalized) return 'general';
  let bestId: AiImageResolvedTemplateId = 'general';
  let bestScore = 0;
  for (const rule of TEMPLATE_KEYWORDS) {
    const globalRe = new RegExp(rule.pattern.source, 'gi');
    const matches = normalized.match(globalRe);
    const score = matches ? matches.length : 0;
    if (score > bestScore) {
      bestScore = score;
      bestId = rule.id;
    }
  }
  return bestId;
}
