// Optional EGO readback on the material step. No writes, navigation, or network access.
export async function readMaterialCards(page) {
  return page.evaluate(() => {
    const visible = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
    const all = (root, selector) => [...root.querySelectorAll(selector)].filter(visible);
    const panels = all(document, '[class*="materialGroups__"]').filter(e => e.innerText.includes("商品主图"));
    if (panels.length !== 1) throw Error("未找到唯一商品材料区，请按页面重新核图");
    const panel = panels[0];
    const sections = all(panel, '[class*="materialFormItem__"]');
    function section(label, optional = false) {
      const found = sections.filter(e => e.innerText.trim()
        .replace(/^(?:清空\s*)?[*＊]?\s*/, "").startsWith(label));
      if (optional && !found.length) return null;
      if (found.length !== 1) throw Error(label + "区域不唯一，不能根据空上传框推断缺图");
      return found[0];
    }
    const main = section("商品主图", true);
    const detail = section("商品详情");
    const sku = section("更多资料");
    if (detail.contains(sku) || sku.contains(detail)) throw Error("上传区域重叠");
    const skip = 'aside,[role="dialog"],[role="tooltip"],[class*="image-preview-mask"],[class*="image-preview-wrap"]';
    const card = '[aria-roledescription="sortable"],[class*="dragEnterBoxNew"],[draggable="true"]:not(img)';
    const photos = all(panel, 'img[alt="."], [aria-roledescription="sortable"] img, [class*="dragEnterBoxNew"] img')
      .filter(img => !img.closest(skip));
    function group(e) {
      if (detail.contains(e)) return "detail";
      if (sku.contains(e)) return "sku";
      if (main ? main.contains(e) : !sections.some(section => section.contains(e))) return "main";
      throw Error("素材所属分区不明确，请目视核对");
    }
    const result = {main: [], detail: [], sku: []};
    if (/上传中|上传失败|正在上传/.test(panel.innerText) || panel.matches('[aria-busy="true"]') ||
        all(panel, '[aria-busy="true"]').length)
      throw Error("有未完成的上传，先核实状态，不重传");
    const roots = new Set();
    for (const img of photos) {
      if (!img.complete || img.naturalWidth <= 1) throw Error("缩略图仍在加载或已损坏");
      const box = img.closest(card);
      if (box && roots.has(box)) throw Error("单张卡片出现多个预览，请目视核图");
      if (box) roots.add(box);
      const hints = [img.getAttribute("alt"), img.getAttribute("title"), box?.getAttribute("data-filename")]
        .filter(v => v && !/[\\/?#\r\n]/.test(v) && /\.(jpe?g|png|webp|avif)$/i.test(v));
      const names = [...new Set(hints)];
      result[group(img)].push({file: names.length === 1 ? names[0] : null,
        width: img.naturalWidth, height: img.naturalHeight});
    }
    for (const box of all(panel, card)) {
      if (!box.closest(skip) && !photos.some(img => box.contains(img))) throw Error("存在未读到的素材卡片");
    }
    if (!photos.length) throw Error("无法核对任何图片，不能据此重传");
    return result;
  });
}
