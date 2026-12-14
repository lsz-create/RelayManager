"""生成蓝色网络节点 Logo（透明背景、多尺寸 ICO）。

设计：蓝色圆角方块 + 白色三节点网络连线，与界面 AppIcon 矢量绘制一致。
"""
from pathlib import Path

from PIL import Image, ImageDraw

SIZES = [16, 24, 32, 48, 64, 128, 256]
BASE = 256


def render(size: int) -> Image.Image:
    # 高分辨率绘制后缩小，保证小尺寸清晰
    img = Image.new("RGBA", (BASE, BASE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # 蓝色圆角背景
    d.rounded_rectangle((8, 8, 248, 248), radius=56, fill=(37, 99, 235, 255))
    # 三个白色节点与中心连线（蓝色网络节点）
    cx, cy = 128, 128
    nodes = [(cx, 66), (70, 174), (186, 174), (cx, cy)]
    for a, b in ((0, 3), (1, 3), (2, 3)):
        d.line((nodes[a][0], nodes[a][1], nodes[b][0], nodes[b][1]),
               fill=(255, 255, 255, 235), width=11)
    for x, y in nodes:
        r = 17 if (x, y) == (cx, cy) else 15
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    out = Path(__file__).resolve().parent / "app.ico"
    base = render(BASE)
    base.save(out, format="ICO", sizes=[(s, s) for s in SIZES])
    print(f"app.ico created: {out} sizes={SIZES}")


if __name__ == "__main__":
    main()
