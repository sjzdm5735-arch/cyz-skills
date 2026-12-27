"""Private inspection sheets and conservative reconciliation of visible upload cards."""
from io import BytesIO
from pathlib import Path


def overview(files, folder, target):
    if target.is_symlink():
        raise ValueError("预览目标不能是符号链接")
    target = target.resolve()
    if target.suffix.lower() not in (".jpg", ".jpeg") or target.is_relative_to(folder.resolve()):
        raise ValueError("请在商品目录外指定新的 JPG 预览路径")
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError:
        return {"pages": [], "note": "未安装 Pillow，请按清单查看原图"}
    items = [(letter + str(pic["n"] or "?"), pic["file"])
             for group, letter in (("main", "M"), ("sku", "S"), ("detail", "D"))
             for pic in files[group]]
    pages = [target if not i else target.with_name(f"{target.stem}-{i+1}{target.suffix}")
             for i in range((len(items) + 24) // 25)]
    if any(path.exists() or path.is_symlink() for path in pages):
        raise ValueError("已有同名预览，请指定新文件名")
    unavailable = []
    for index, path in enumerate(pages):
        group = items[25 * index:25 * (index + 1)]
        sheet = Image.new("RGB", (5 * 244, ((len(group) + 4) // 5) * 226), "#eff1f5")
        draw = ImageDraw.Draw(sheet)
        for pos, (label, filename) in enumerate(group):
            x, y = pos % 5 * 244, pos // 5 * 226
            draw.text((x + 7, y + 3), label, fill="#0d2041")
            try:
                with Image.open(filename) as img:
                    if img.width * img.height > 28_000_000:
                        raise ValueError("inspect original")
                    img.draft("RGB", (488, 452))
                    img.thumbnail((238, 203))
                    thumb = ImageOps.exif_transpose(img)
                    thumb.thumbnail((238, 203))
                    sheet.paste(thumb, (x + (244 - thumb.width) // 2, y + 19))
            except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
                unavailable.append(label)
                draw.text((x + 7, y + 35), "See original", fill="#8c280e")
        buf = BytesIO()
        sheet.save(buf, "JPEG", quality=84)
        with path.open("xb") as stream:
            stream.write(buf.getvalue())
    return {"pages": [str(page) for page in pages], "inspect_original": unavailable}


def in_order(actual, expected):
    return isinstance(actual, list) and all(type(i) is int for i in actual) and actual == expected


def reconcile(files, cards):
    """Use separately observed file names or confirmed numbers. Never infer identity from position."""
    if not {"main", "detail"} <= set(cards) <= set(files):
        raise ValueError("请分区读取 main、detail，素材页可附 sku")
    result = {}
    for tag, inputs in cards.items():
        wanted = [pic["n"] for pic in files[tag]]
        names = {Path(pic["file"]).name: pic["n"] for pic in files[tag]}
        if (not isinstance(inputs, list) or wanted != list(range(1, 1 + len(wanted)))
                or len(names) != len(wanted)):
            raise ValueError(tag + " 分区或基线顺序有歧义")
        seen = []
        for raw in inputs:
            number = raw if type(raw) is int else names.get(raw) if isinstance(raw, str) else None
            if number not in wanted or number in seen:
                raise ValueError(tag + " 存在重复、未知或未核实的缩略图，请查看页面后再操作")
            seen.append(number)
        missing = [Path(pic["file"]).name for pic in files[tag] if pic["n"] not in seen]
        step = None
        if not missing and seen != wanted:
            # Re-read after each drag because asynchronous uploads can change the order.
            index = next(i for i, n in enumerate(wanted) if seen[i] != n)
            step = {"number": wanted[index], "from": seen.index(wanted[index]) + 1, "to": index + 1}
        result[tag] = {"ready": seen == wanted, "seen": seen, "missing": missing, "move": step}
    return result
