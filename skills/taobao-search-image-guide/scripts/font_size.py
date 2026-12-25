"""Calculate the recommended marketing font size in exported pixels."""
import argparse
from decimal import Decimal, InvalidOperation

def positive(value):
    try:
        n = Decimal(value)
        if n.is_finite() and n > 0:
            return n
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError("字号必须是有限正数")

def minimum(w, h):
    return (min(w, h) * 3 + 99) // 100

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("width", type=int)
    p.add_argument("height", type=int)
    p.add_argument("--font", type=positive, help="最终导出时的营销字号 px")
    a = p.parse_args()
    s = min(a.width, a.height)
    if s <= 0:
        p.error("宽高必须为正整数")
    target = Decimal(s) * Decimal("0.03")
    print(f"短边 {s}px，营销文字建议不低于 {target:f}px，整数字号可用 {minimum(a.width,a.height)}px 起。")
    if a.font is not None:
        print("低于建议值" if a.font < target else "达到字号建议值")
