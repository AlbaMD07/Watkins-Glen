"""Spain's flag for the menus and the race-intro waver (KMT painted Kuwait's; review finding 3).

Red / yellow / red, the yellow band twice as tall as each red one (1:2:1), official colours (red #AA151B,
yellow #F1BF00; never desaturated).  The civil flag, without the coat of arms.  It is symmetric top to bottom,
so it cannot be hung upside down.
"""
import numpy as np

RED = (0xAA, 0x15, 0x1B)
YELLOW = (0xF1, 0xBF, 0x00)


def paint_spain(flag: np.ndarray) -> None:
    """In place, as KMT's paint_kuwait: rows = the flag's height (row 0 at the top), columns from the hoist."""
    h = flag.shape[0]
    a, b = int(round(h / 4)), int(round(3 * h / 4))
    flag[:a, :, :3] = RED
    flag[a:b, :, :3] = YELLOW
    flag[b:, :, :3] = RED


def spain_image(w: int, h: int):
    from PIL import Image
    arr = np.zeros((h, w, 3), np.uint8)
    paint_spain(arr)
    return Image.fromarray(arr, "RGB")
