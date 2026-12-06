"""Watkins Glen's menu pictures and flags, as PNGs for kuwaitpkg.ui_art.apply.

Watkins Glen (lesson 17): LilSki's only picture is ui/boot/preview.png, 355 x 222 px; Road America's was 1920 x 1080.
Blown up 5.4 times it would be a blur in a 1920 x 1080 slot, so the pictures are drawn from the track's own data
instead (no art of his): the circuit coloured by its height (map_art), the Boot drawn close (scene 1), the official
turn map (scene 2) and the lap's height profile (scene 3); the title block and flags as Road America's.  Road
America's text follows.

Road America's menu pictures and flags, as PNGs for kuwaitpkg.ui_art.apply (private: uses LilSki's art).

Aragón's tool, adapted.  Why: every package carries route4's load-test placeholders (the KUWAIT flag on the flag
slots and "TEST H11 - Kuwait" on the previews); these replace them:

  flag_rectangle(_small), flag_circle   the United States (the Track row's nationality, as stock tracks show their
                                        country): tools/wglen/us_flags.py, 13 stripes, 50 stars, canton at the hoist
  preview_background                    LilSki's loading picture (ui/preview.png: the Sargento bridge) with the
                                        title block: US flag + UNITED STATES, ROAD AMERICA, stats
  preview_small, preview_scene_1/3      the same picture, without text, cropped differently (LilSki ships one)
  preview_scene_2                       the turn-number map, layout() (official T1-T14)
  session_image                         the bridge, cropped to 848 x 356
spline / spline_large stay route4's (drawn from the package's own geometry).
Colours are not graded down (CLAUDE.md: never desaturate).

`apply` = kuwaitpkg.ui_art.apply on the package (every IMAGE_SPEC key that has a PNG), written to a new folder.
Run it on the build package (watkins) before tools/wglen/shipcode.py.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
FN = ROOT / "third_party_private/wg_ac"
GD = ROOT / "work/wg_v1/gamedata"
TRACK = json.loads((ROOT / "tracks/watkins_glen/track.json").read_text())
FONT_DIR = Path("/usr/share/fonts/opentype/inter")
sys.path.insert(0, str(ROOT / "tools/wglen"))
from us_flags import BLUE as US_BLUE, RED as US_RED, us_image  # noqa: E402
SIZES = {"preview_background": (1920, 1080), "preview_scene_1": (1920, 1080), "preview_scene_2": (1920, 1080),
         "preview_scene_3": (1920, 1080), "preview_small": (1244, 700), "session_image": (848, 356),
         "flag_circle": (28, 28), "flag_rectangle": (100, 64), "flag_rectangle_small": (40, 28)}


def font(size, weight="ExtraBold"):
    for f in (FONT_DIR / f"Inter-{weight}.otf", FONT_DIR / "Inter-Bold.otf",
              Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")):
        if f.is_file():
            return ImageFont.truetype(str(f), size)
    return ImageFont.load_default()


def usa(w: int, h: int) -> Image.Image:
    return us_image(w, h)


def flag_circle(sz: int) -> Image.Image:          # route4.flag_circle's shape with the US flag
    f = usa(sz * 4, sz * 4).resize((sz, sz), Image.LANCZOS).convert("RGBA")
    big = Image.new("L", (sz * 8, sz * 8), 0)
    ImageDraw.Draw(big).ellipse([4, 4, sz * 8 - 5, sz * 8 - 5], fill=255)
    f.putalpha(big.resize((sz, sz), Image.LANCZOS))
    ring = Image.new("RGBA", (sz * 8, sz * 8), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([4, 4, sz * 8 - 5, sz * 8 - 5], outline=(255, 255, 255, 255), width=sz // 2)
    f.alpha_composite(ring.resize((sz, sz), Image.LANCZOS))
    return f


def cover(img: Image.Image, w: int, h: int, focus=(0.5, 0.5)) -> Image.Image:
    k = max(w / img.width, h / img.height)
    r = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    x = int((r.width - w) * focus[0])
    y = int((r.height - h) * focus[1])
    return r.crop((x, y, x + w, y + h))


def title_block(img: Image.Image, stats: str) -> Image.Image:
    out = img.convert("RGBA")
    w, h = out.size
    gx = np.linspace(1, 0, w)[None, :]
    gy = np.linspace(0, 1, h)[:, None] ** 2.2
    band = (np.clip(np.clip(gx * 1.9 - 0.35, 0, 1) * (0.35 + 0.65 * gy) + 0.25 * gy, 0, 1) * 215).astype(np.uint8)
    out.alpha_composite(Image.merge("RGBA", (*[Image.new("L", (w, h), 8)] * 3, Image.fromarray(band, "L"))))
    d = ImageDraw.Draw(out)
    s = h / 1080
    x0, y0 = int(80 * s), int(735 * s)
    fh = int(26 * s)
    fw = int(fh * 1.5)
    out.alpha_composite(usa(fw, fh).convert("RGBA"), (x0, y0))
    d.text((x0 + fw + int(14 * s), y0 + fh // 2), TRACK["menu"]["strings"]["country_name"].upper(),
           font=font(int(30 * s), "Bold"), fill=(235, 235, 235), anchor="lm")
    d.text((x0 - int(4 * s), y0 + int(fh + 24 * s)), TRACK["name"].upper(), font=font(int(96 * s)),
           fill=(255, 255, 255), anchor="la")
    d.text((x0, y0 + int(fh + 170 * s)), stats, font=font(int(32 * s), "SemiBold"),
           fill=(225, 225, 225), anchor="lm")
    return out.convert("RGB")


def layout(w: int, h: int) -> Image.Image:
    rows = list(csv.DictReader(open(GD / "centerline.csv")))
    p = np.array([[float(r["x"]), float(r["y"])] for r in rows])
    s = np.array([float(r["s_m"]) for r in rows])
    ss = 2
    W, H = w * ss, h * ss
    lo, hi = p.min(0), p.max(0)
    top = 230 * ss                                         # the title's band
    k = min((W * 0.86) / (hi - lo)[0], (H - top - 150 * ss) / (hi - lo)[1])   # room for the numbers outside
    q = np.stack([(p[:, 0] - (lo[0] + hi[0]) / 2) * k + W / 2,
                  -(p[:, 1] - (lo[1] + hi[1]) / 2) * k + top + (H - top) / 2], 1)
    im = Image.new("RGB", (W, H), (22, 24, 30))
    d = ImageDraw.Draw(im)
    pts = [tuple(x) for x in np.vstack([q, q[:1]])]
    d.line(pts, fill=(255, 255, 255), width=int(16 * ss), joint="curve")
    d.line(pts, fill=(60, 64, 72), width=int(8 * ss), joint="curve")
    c = q[0]
    d.rectangle([c[0] - 10 * ss, c[1] - 10 * ss, c[0] + 10 * ss, c[1] + 10 * ss], fill=US_RED)
    cen = q.mean(0)
    for r in csv.DictReader(open(ROOT / "tracks/watkins_glen/corners_official.csv")):
        a = float(r["apex_s"])
        j = int(np.searchsorted(s, a)) % len(q)
        m = (q[j - 25] + q[(j + 25) % len(q)]) / 2       # chord midpoint: inside the bend
        n = q[j] - m
        if np.hypot(*n) < 1e-6:
            n = q[j] - cen
        n = n / (np.hypot(*n) or 1)                       # outward: the number sits outside the apex
        t = q[j] + n * 40 * ss
        d.ellipse([t[0] - 20 * ss, t[1] - 20 * ss, t[0] + 20 * ss, t[1] + 20 * ss], fill=(255, 255, 255))
        d.text(tuple(t), r["label"].lstrip("T"), font=font(22 * ss, "Bold"), fill=(20, 20, 20), anchor="mm")
    d.text((60 * ss, 60 * ss), TRACK["name"].upper(), font=font(56 * ss), fill=(255, 255, 255), anchor="la")
    d.text((60 * ss, 140 * ss), "Grand Prix circuit  ·  official turn numbers", font=font(30 * ss, "SemiBold"),
           fill=(200, 200, 200), anchor="la")
    return im.resize((w, h), Image.LANCZOS)


RAMP = [(0.0, (40, 110, 255)), (0.35, (0, 200, 220)), (0.65, (255, 205, 0)), (1.0, (255, 60, 70))]   # vivid


def ramp(t: np.ndarray) -> np.ndarray:
    xs = [r[0] for r in RAMP]
    return np.stack([np.interp(t, xs, [r[1][c] for r in RAMP]) for c in range(3)], -1)


def lap():
    rows = list(csv.DictReader(open(GD / "centerline.csv")))
    p = np.array([[float(r["x"]), float(r["y"])] for r in rows])
    z = np.array([float(r["z"]) for r in rows])
    s = np.array([float(r["s_m"]) for r in rows])
    return p, z, s


def map_art(w: int, h: int, box=None, numbers=False, margin=(0.08, 0.08, 0.08, 0.08), legend=True) -> Image.Image:
    """The circuit coloured by its height (blue low -> red high), a white edge, on a dark ground; box = (s0, s1) to
    draw that part of the lap large (the rest faint), numbers = the official turns."""
    p, z, s = lap()
    ss = 2
    W, H = w * ss, h * ss
    sel = np.ones(len(p), bool) if box is None else (s >= box[0]) & (s <= box[1])
    lo, hi = p[sel].min(0), p[sel].max(0)
    l, t, r, b = margin
    k = min(W * (1 - l - r) / (hi - lo)[0], H * (1 - t - b) / (hi - lo)[1])
    cx, cy = W * (l + (1 - l - r) / 2), H * (t + (1 - t - b) / 2)
    q = np.stack([(p[:, 0] - (lo[0] + hi[0]) / 2) * k + cx, -(p[:, 1] - (lo[1] + hi[1]) / 2) * k + cy], 1)
    im = Image.new("RGB", (W, H), (16, 18, 24))
    d = ImageDraw.Draw(im)
    for gx in range(0, W, 60 * ss):                                    # a fine grid: the drawing's ground
        d.line([(gx, 0), (gx, H)], fill=(24, 27, 34), width=ss)
    for gy in range(0, H, 60 * ss):
        d.line([(0, gy), (W, gy)], fill=(24, 27, 34), width=ss)
    wid = max(10, int(min(W, H) / 70)) if box is None else int(min(W, H) / 45)
    pts = [tuple(x) for x in np.vstack([q, q[:1]])]
    d.line(pts, fill=(235, 238, 242), width=wid + 6 * ss, joint="curve")
    for x in q:
        e = (wid + 6 * ss) / 2
        d.ellipse([x[0] - e, x[1] - e, x[0] + e, x[1] + e], fill=(235, 238, 242))
    lev = np.round((z - z.min()) / max(np.ptp(z), 1e-6) * 48).astype(int)      # 49 colour steps, drawn in runs that
    col = ramp(lev / 48).astype(int)                                            # overlap (no seams between strokes)
    key = lev * 2 + sel
    starts = np.r_[0, np.flatnonzero(np.diff(key)) + 1]
    ends = np.r_[starts[1:], len(q)]
    for a, b in zip(starts, ends):
        idx = np.arange(max(a - 2, 0), min(b + 3, len(q) + 1)) % len(q)
        c = tuple(col[a]) if sel[a] else tuple((col[a] * 0.35 + 20).astype(int))
        d.line([tuple(x) for x in q[idx]], fill=c, width=wid, joint="curve")
        for x in q[idx]:                                   # PIL leaves hairline gaps between wide segments: discs fill them
            d.ellipse([x[0] - wid / 2, x[1] - wid / 2, x[0] + wid / 2, x[1] + wid / 2], fill=c)
    c0 = q[0]
    d.rectangle([c0[0] - wid, c0[1] - wid, c0[0] + wid, c0[1] + wid], fill=(255, 255, 255), outline=(16, 18, 24),
                width=ss * 2)
    if numbers:
        cen = q[sel].mean(0)
        for rr in csv.DictReader(open(ROOT / "tracks/watkins_glen/corners_official.csv")):
            a = float(rr["apex_s"])
            if box is not None and not (box[0] <= a <= box[1]):
                continue
            j = int(np.searchsorted(s, a)) % len(q)
            m = (q[j - 25] + q[(j + 25) % len(q)]) / 2
            n = q[j] - m
            if np.hypot(*n) < 1e-6:
                n = q[j] - cen
            n = n / (np.hypot(*n) or 1)
            tt = q[j] + n * (wid * 2.2 + 24 * ss)
            R = 24 * ss
            d.ellipse([tt[0] - R, tt[1] - R, tt[0] + R, tt[1] + R], fill=(255, 255, 255))
            d.text(tuple(tt), rr["label"].lstrip("T"), font=font(26 * ss, "Bold"), fill=(16, 18, 24), anchor="mm")
    if legend:
        lw, lh = 260 * ss, 14 * ss
        x0, y0 = W - lw - 60 * ss, H - 70 * ss
        bar = ramp(np.linspace(0, 1, lw)).astype(np.uint8)[None].repeat(lh, 0)
        im.paste(Image.fromarray(bar, "RGB"), (x0, y0))
        f = font(20 * ss, "SemiBold")
        d.text((x0, y0 - 10 * ss), "lowest", font=f, fill=(210, 210, 210), anchor="lb")
        d.text((x0 + lw, y0 - 10 * ss), f"+{np.ptp(z):.0f} m", font=f, fill=(210, 210, 210), anchor="rb")
    return im.resize((w, h), Image.LANCZOS)


def profile(w: int, h: int) -> Image.Image:
    """The lap's height profile with the official turns: the Glen's climbs and drops."""
    p, z, s = lap()
    ss = 2
    W, H = w * ss, h * ss
    im = Image.new("RGB", (W, H), (16, 18, 24))
    d = ImageDraw.Draw(im)
    x0, x1, y0, y1 = 120 * ss, W - 100 * ss, 300 * ss, H - 160 * ss
    X = x0 + (s - s.min()) / np.ptp(s) * (x1 - x0)
    zz = (z - z.min()) / max(np.ptp(z), 1e-6)
    Y = y1 - zz * (y1 - y0)
    col = ramp(zz).astype(int)
    for i in range(len(X) - 1):
        d.polygon([(X[i], y1), (X[i], Y[i]), (X[i + 1], Y[i + 1]), (X[i + 1], y1)], fill=tuple((col[i] * 0.45).astype(int)))
    for i in range(len(X) - 1):
        d.line([(X[i], Y[i]), (X[i + 1], Y[i + 1])], fill=tuple(col[i]), width=6 * ss)
    f = font(24 * ss, "Bold")
    for rr in csv.DictReader(open(ROOT / "tracks/watkins_glen/corners_official.csv")):
        a = float(rr["apex_s"])
        j = int(np.searchsorted(s, a)) % len(X)
        d.line([(X[j], Y[j] - 14 * ss), (X[j], Y[j] - 60 * ss)], fill=(235, 235, 235), width=2 * ss)
        R = 22 * ss
        d.ellipse([X[j] - R, Y[j] - 60 * ss - 2 * R, X[j] + R, Y[j] - 60 * ss], fill=(255, 255, 255))
        d.text((X[j], Y[j] - 60 * ss - R), rr["label"].lstrip("T"), font=f, fill=(16, 18, 24), anchor="mm")
    g = font(22 * ss, "SemiBold")
    for km in range(0, int(s.max() / 1000) + 1):
        xx = x0 + km * 1000 / np.ptp(s) * (x1 - x0)
        d.line([(xx, y1), (xx, y1 + 12 * ss)], fill=(160, 160, 160), width=2 * ss)
        d.text((xx, y1 + 20 * ss), f"{km} km", font=g, fill=(170, 170, 170), anchor="mt")
    d.text((60 * ss, 60 * ss), TRACK["name"].upper(), font=font(56 * ss), fill=(255, 255, 255), anchor="la")
    d.text((60 * ss, 140 * ss), f"the lap's height  ·  {np.ptp(z):.0f} m from its lowest point to its highest",
           font=font(30 * ss, "SemiBold"), fill=(200, 200, 200), anchor="la")
    return im.resize((w, h), Image.LANCZOS)


def make(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    st = TRACK["menu"]["stats"]
    stats = f"{st['circuit_length']}   ·   {st['corners']} turns   ·   clockwise"
    hero = map_art(1920, 1080, margin=(0.42, 0.06, 0.05, 0.06))          # the circuit right of the title block
    boot = [float(r["apex_s"]) for r in csv.DictReader(open(ROOT / "tracks/watkins_glen/corners_official.csv"))
            if r["label"] in ("T6", "T9")]
    imgs = {
        "preview_background": title_block(hero, stats),
        "preview_scene_1": map_art(1920, 1080, box=(boot[0] - 150, boot[1] + 150), numbers=True,
                                   margin=(0.12, 0.12, 0.12, 0.12)),
        "preview_scene_2": layout(1920, 1080),
        "preview_scene_3": profile(1920, 1080),
        "preview_small": map_art(1244, 700, margin=(0.06, 0.06, 0.06, 0.06), legend=False),
        "session_image": map_art(848, 356, margin=(0.04, 0.06, 0.04, 0.06), legend=False),
        "flag_circle": flag_circle(28),
        "flag_rectangle": usa(100, 64),
        "flag_rectangle_small": usa(40, 28),
    }
    rep = {}
    for k, im in imgs.items():
        assert im.size == SIZES[k], (k, im.size)
        im.save(out / f"{k}.png")
        rep[k] = list(im.size)
    return rep


def roundtrip(art: Path) -> dict:
    """Encode each PNG in its route4 format and decode it back (mean absolute error per channel)."""
    sys.path.insert(0, str(ROOT / "tools/wglen"))
    import kmt_run
    kmt_run.install()
    from kuwaitpkg import route4 as R4
    rep = {}
    for key, (w, h, fmt) in R4.IMAGE_SPEC.items():
        f = art / f"{key}.png"
        if not f.is_file():
            continue
        img = Image.open(f).convert("RGBA").resize((w, h), Image.LANCZOS)
        dec = R4.decode(fmt, w, h, R4.encode(img, fmt))
        rep[key] = round(float(np.abs(dec.astype(int) - np.asarray(img).astype(int)).mean()), 2)
    return rep


def apply_pkg(pkg: Path, art: Path, dst: Path, tag: str | None) -> list:
    import shutil
    sys.path.insert(0, str(ROOT / "tools/wglen"))
    import kmt_run
    kmt_run.install()
    from egoformats.erp import Erp
    from kuwaitpkg import ui_art
    man = json.loads((pkg / "manifest.json").read_text())
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(pkg, dst, ignore=shutil.ignore_patterns("*.erp"))
    erp = Erp.read(pkg / man["erp"])
    e = Erp(erp.version)
    e.resources, done = ui_art.apply(erp.resources, art)
    e.write(dst / man["erp"])
    if tag:
        m = json.loads((dst / "manifest.json").read_text())
        m["version"] = f"0.{tag}"
        (dst / "manifest.json").write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n")
    return done


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "make":
        print(json.dumps({"made": make(Path(a[1])), "encode_roundtrip_mae": roundtrip(Path(a[1]))}, indent=1))
    elif a[0] == "apply":
        tag = a[a.index("--tag") + 1] if "--tag" in a else None
        print("pictures replaced:", apply_pkg(Path(a[1]), Path(a[2]), Path(a[3]), tag))
