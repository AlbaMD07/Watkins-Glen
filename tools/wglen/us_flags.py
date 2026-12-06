"""The United States flag for the menus and the race-intro waver (KMT painted Kuwait's, Aragón Spain's).

13 horizontal stripes, red at the top and bottom (7 red, 6 white); the blue canton at the hoist, top left (column 0 is
the hoist, row 0 the top, as KMT's paint_kuwait), 7 stripes tall and 2/5 of the fly wide (0.76 : 1.9), with 50
white five-pointed stars in 9 rows of 6 and 5 (US Code, Title 4).  Colours: Old Glory Red #B22234, Old Glory Blue
#3C3B6E, white (never desaturated).
"""
import math

import numpy as np

RED = (0xB2, 0x22, 0x34)
WHITE = (0xFF, 0xFF, 0xFF)
BLUE = (0x3C, 0x3B, 0x6E)


def _star(cx, cy, r):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.382
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def paint_us(flag: np.ndarray) -> None:
    """In place: rows = the flag's height (row 0 at the top), columns from the hoist."""
    from PIL import Image, ImageDraw
    h, w = flag.shape[:2]
    ss = 4                                            # supersampled, then reduced: clean stars on small textures
    img = Image.new("RGB", (w * ss, h * ss), WHITE)
    d = ImageDraw.Draw(img)
    H, W = h * ss, w * ss
    for i in range(13):
        if i % 2 == 0:
            d.rectangle([0, round(i * H / 13), W, round((i + 1) * H / 13) - 1], fill=RED)
    ch, cw = 7 * H / 13, 0.4 * W
    d.rectangle([0, 0, round(cw) - 1, round(ch) - 1], fill=BLUE)
    r = 0.0616 * H / 2 * (ch / (7 / 13 * H))          # star diameter 0.0616 of the hoist
    for row in range(9):
        cols = 6 if row % 2 == 0 else 5
        y = ch * (row + 1) / 10
        for c in range(cols):
            x = cw * ((2 * c + 1) if row % 2 == 0 else (2 * c + 2)) / 12
            d.polygon(_star(x, y, r), fill=WHITE)
    small = np.asarray(img.resize((w, h), Image.LANCZOS))
    flag[:, :, :3] = small


def us_image(w: int, h: int):
    from PIL import Image
    arr = np.zeros((h, w, 3), np.uint8)
    paint_us(arr)
    return Image.fromarray(arr, "RGB")


if __name__ == "__main__":
    import sys
    us_image(380, 200).save(sys.argv[1] if len(sys.argv) > 1 else "us_flag.png")
