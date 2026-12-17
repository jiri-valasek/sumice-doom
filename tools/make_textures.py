#!/usr/bin/env python3
"""
Procedurální retro textury pro Šumice (měřítko 32 px = 1 m, jako 1 texel = 1 jednotka Doomu).
Výstup: build/pk3/textures, build/pk3/flats, build/pk3/sprites, build/pk3/graphics.
Tohle jsou provizorní textury; později je nahradí fotky fasád ze Šumic.
"""
import os, math, struct, random
import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'pk3')
RNG = np.random.default_rng(42)


def hexc(s):
    s = s.lstrip('#')
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float64)


def tnoise(w, h, cell, octaves=3, seed=None):
    """dlaždicový value noise 0..1"""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cw, ch = max(1, w // cell), max(1, h // cell)
        g = rng.random((ch, cw))
        ys = np.arange(h) * ch / h
        xs = np.arange(w) * cw / w
        y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
        ty = (ys - y0)[:, None]; tx = (xs - x0)[None, :]
        ty = ty * ty * (3 - 2 * ty); tx = tx * tx * (3 - 2 * tx)
        y1 = (y0 + 1) % ch; x1 = (x0 + 1) % cw
        a = g[y0][:, x0]; b = g[y0][:, x1]; c = g[y1][:, x0]; d = g[y1][:, x1]
        out += amp * ((a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty)
        tot += amp
        amp *= 0.5
        cell = max(1, cell // 2)
    return out / tot


def speckle(w, h, amt, seed=None):
    rng = np.random.default_rng(seed)
    return (rng.random((h, w)) - 0.5) * amt


def colorize(base, var, w, h, cell=16, sp=0.12, seed=None):
    n = tnoise(w, h, cell, 3, seed) - 0.5
    s = speckle(w, h, sp, seed)
    f = 1 + n * var + s
    img = hexc(base)[None, None, :] * f[:, :, None]
    return img


def posterize(img, levels=24):
    """retro: omezení barev"""
    img = np.clip(img, 0, 255)
    q = 256 / levels
    return (np.floor(img / q) * q + q / 2).clip(0, 255)


def save(img, path, grab=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(img, np.ndarray):
        arr = np.clip(img, 0, 255).astype(np.uint8)
        im = Image.fromarray(arr, 'RGBA' if arr.shape[2] == 4 else 'RGB')
    else:
        im = img
    info = None
    if grab is not None:
        info = PngImagePlugin.PngInfo()
        info.add(b'grAb', struct.pack('>ii', *grab))
    im.save(path, pnginfo=info)


# ---------------------------------------------------------------------------------
# STĚNY
# ---------------------------------------------------------------------------------
def window(a, x, y, w, h, frame=(244, 244, 239), glass=(61, 76, 92), cross=True, sill=True):
    a[y:y + h, x:x + w] = frame
    gy0, gx0 = y + 2, x + 2
    gw, gh = w - 4, h - 4
    g = np.zeros((gh, gw, 3))
    for j in range(gh):
        t = j / max(1, gh - 1)
        g[j] = np.array(glass) * (1.25 - 0.45 * t)
    # odlesk
    for k in range(gw):
        jj = int(gh * 0.15 + k * 0.6)
        if 0 <= jj < gh:
            g[jj, k] = np.minimum(255, g[jj, k] + 45)
    a[gy0:gy0 + gh, gx0:gx0 + gw] = g
    if cross:
        a[gy0:gy0 + gh, x + w // 2 - 1:x + w // 2 + 1] = frame
        a[gy0 + gh // 3:gy0 + gh // 3 + 2, gx0:gx0 + gw] = frame
    if sill:
        a[y + h:y + h + 3, x - 2:x + w + 2] = (190, 190, 186)
        a[y + h + 3:y + h + 4, x - 2:x + w + 2] = (120, 118, 112)
    # stín ostění
    a[y:y + h, x - 1] = a[y:y + h, x - 1] * 0.8


def plaster_wall(name, color, h=96, w=128, win=True, wins=1, seed=0, top_band=None, win_h=44):
    a = colorize(color, 0.10, w, h, 16, 0.06, seed)
    # jemné stékání špíny
    streak = tnoise(w, 1, 8, 2, seed + 1)[0]
    for j in range(h):
        a[j] *= (1 - 0.06 * (j / h) * streak)[:, None]
    if top_band is not None:
        a[0:4] = hexc(top_band)
        a[4:5] *= 0.75
    if win:
        ww = 38
        gap = w / wins
        for k in range(wins):
            x = int(gap * k + gap / 2 - ww / 2)
            window(a, x, 14, ww, win_h)
    save(posterize(a), os.path.join(OUT, 'textures', name + '.png'))


def church_wall():
    w, h = 136, 320
    a = colorize('#ecc56a', 0.08, w, h, 16, 0.05, 11)
    white = hexc('#f7f4ec')
    a[0:18] = white; a[18:20] *= 0.7          # římsa
    a[h - 16:h] = hexc('#bfae8a')               # sokl
    # vysoké okno s obloukem
    x, y, ww, wh = 49, 52, 38, 120
    for j in range(wh + 6):
        for i in range(ww + 12):
            dx = (i - (ww + 12) / 2)
            r = (ww + 12) / 2
            yy = y - 6 + j
            top = y - 6 + r - math.sqrt(max(0, r * r - dx * dx))
            if yy >= top:
                a[yy, x - 6 + i] = white
    for j in range(wh):
        for i in range(ww):
            dx = i - ww / 2
            r = ww / 2
            top = r - math.sqrt(max(0, r * r - dx * dx))
            if j >= top:
                t = j / wh
                a[y + j, x + i] = np.array([70, 88, 110]) * (1.2 - 0.4 * t)
    a[y:y + wh, x + ww // 2 - 1:x + ww // 2 + 1] = white
    for k in range(1, 4):
        a[y + k * wh // 4, x:x + ww] = white
    # lizény
    a[20:h - 16, 0:6] = white * 0.97
    a[20:h - 16, w - 6:w] = white * 0.97
    save(posterize(a), os.path.join(OUT, 'textures', 'CHURCHW.png'))


def tower_wall():
    w, h = 192, 736   # 6 m x 23 m
    a = colorize('#ecc56a', 0.08, w, h, 16, 0.05, 12)
    white = hexc('#f7f4ec')
    a[0:16] = white; a[16:18] *= 0.7
    # hodiny 1,6–3,4 m pod vrcholem
    cy, cx, r = 80, w // 2, 30
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    a[d < r + 4] = white * 0.9
    a[d < r] = white
    a[(d > r - 3) & (d < r)] = (40, 40, 40)
    for k in range(12):
        ang = k * math.pi / 6
        for t in range(r - 9, r - 4):
            a[int(cy + t * math.sin(ang)), int(cx + t * math.cos(ang))] = (30, 30, 30)
    for t in range(0, 18):
        a[cy - t, cx - 1:cx + 2] = (25, 25, 25)     # malá ručička na 12
    for t in range(0, 13):
        a[cy + int(t * 0.5), cx + t: cx + t + 2] = (25, 25, 25)  # velká ručička
    # zvonicové okno
    for j in range(150, 230):
        for i in range(76, 116):
            dx = i - 96
            top = 150 + 20 - math.sqrt(max(0, 400 - dx * dx))
            if j >= top:
                a[j, i] = (40, 38, 36)
    a[150:232, 72:76] = white; a[150:232, 116:120] = white
    # římsa ve výšce lodi (13 m pod vrcholem)
    a[416 - 6:416 + 4] = white; a[416 + 4:416 + 6] *= 0.7
    # okno nad vstupem a vstup
    window(a, 80, 470, 32, 60, frame=tuple(white), glass=(70, 88, 110), cross=True, sill=True)
    a[h - 140:h, 70:122] = white
    a[h - 132:h, 78:114] = (92, 64, 44)
    a[h - 132:h, 95:97] = (60, 40, 28)
    a[h - 18:h] = hexc('#bfae8a')
    a[18:h - 18, 0:8] = white * 0.97
    a[18:h - 18, w - 8:w] = white * 0.97
    save(posterize(a), os.path.join(OUT, 'textures', 'CHTOWER.png'))


def farm_wall():
    w, h = 128, 128
    a = colorize('#d8d1c2', 0.12, w, h, 16, 0.08, 21)
    for j in range(0, h, 16):     # tvárnice
        a[j:j + 1] *= 0.78
        off = 0 if (j // 16) % 2 == 0 else 32
        for i in range(off, w, 64):
            a[j:j + 16, i:i + 1] *= 0.8
    a[0:48] = colorize('#9da0a2', 0.1, w, 48, 8, 0.05, 22)   # plech nahoře
    for i in range(0, w, 8):
        a[0:48, i:i + 2] *= 0.82
    save(posterize(a), os.path.join(OUT, 'textures', 'FARMW.png'))


def concrete_wall(name='CONCWAL', color='#a9a59b', h=64):
    w = 128
    a = colorize(color, 0.18, w, h, 16, 0.10, 31)
    a[0:4] = hexc('#c9c5bb')
    a[4:5] *= 0.7
    save(posterize(a), os.path.join(OUT, 'textures', name + '.png'))


def horizon():
    w, h = 128, 128
    a = np.zeros((h, w, 3)) + hexc('#b0c0cc')
    save(a, os.path.join(OUT, 'textures', 'HORIZON.png'))


# ---------------------------------------------------------------------------------
# PODLAHY (flats)
# ---------------------------------------------------------------------------------
def flat(name, img):
    save(posterize(img, 28), os.path.join(OUT, 'flats', name + '.png'))


def grass(name, base, seed, flowers=0):
    w = h = 128
    a = colorize(base, 0.28, w, h, 32, 0.22, seed)
    rng = np.random.default_rng(seed)
    for _ in range(flowers):
        x, y = rng.integers(0, w), rng.integers(0, h)
        a[y, x] = [(240, 240, 230), (240, 210, 60), (200, 120, 200)][rng.integers(0, 3)]
    flat(name, a)


def field(name, base, stripe, seed, period=12):
    w = h = 128
    a = colorize(base, 0.18, w, h, 32, 0.18, seed)
    for j in range(h):
        k = (j % period) / period
        a[j] *= 1 + stripe * math.sin(k * 2 * math.pi)
    flat(name, a)


def roof_tiles(name, base, seed, row=11, col=10, metal=False, slate=False):
    w = h = 128
    a = colorize(base, 0.12, w, h, 32, 0.08, seed)
    rng = np.random.default_rng(seed)
    if metal:
        for i in range(0, w, 8):
            a[:, i:i + 2] *= 0.78
            a[:, i + 2:i + 3] *= 1.12
        flat(name, a)
        return
    rows = int(math.ceil(h / row))
    for r in range(rows):
        y0 = r * row
        for j in range(row):
            if y0 + j < h:
                a[y0 + j] *= 0.80 + 0.3 * (j / row)   # každá řada tašek tmavne nahoru
        off = (col // 2) * (r % 2)
        for i in range(off, w + col, col):
            ii = i % w
            a[y0:y0 + row, ii:ii + 1] *= 0.72
        # náhodně jiná taška
        for _ in range(3):
            i = rng.integers(0, w // col) * col + off
            a[y0:y0 + row, i % w:(i % w) + col] *= rng.uniform(0.85, 1.12)
        a[y0:y0 + 1] *= 0.6
    flat(name, a)


def make_flats():
    grass('GRASS1', '#5f8f3c', 1, 10)
    grass('GRASS2', '#79a84a', 2, 40)
    grass('FOREST', '#3c5a2a', 3, 0)
    field('FIELD1', '#8b6b47', 0.16, 4)
    field('FIELD2', '#c9b262', 0.10, 5, 6)
    field('FIELD3', '#8fae4f', 0.14, 6, 8)
    field('FIELD4', '#b8a26a', 0.10, 7, 5)
    # hřiště s pruhy
    a = colorize('#4f9a3c', 0.12, 128, 128, 32, 0.1, 8)
    a[:, :64] *= 1.08
    flat('PITCH', a)
    flat('CLAY', colorize('#c8663e', 0.12, 128, 128, 32, 0.12, 9))
    flat('ASPHALT', colorize('#6f6e6a', 0.14, 128, 128, 32, 0.20, 10))
    # zámková dlažba
    a = colorize('#a29a90', 0.1, 128, 128, 32, 0.1, 11)
    for j in range(0, 128, 8):
        a[j:j + 1] *= 0.7
        off = 0 if (j // 8) % 2 == 0 else 8
        for i in range(off, 128, 16):
            a[j:j + 8, i:i + 1] *= 0.7
    flat('PAVING', a)
    flat('DIRT', colorize('#a48c64', 0.25, 128, 128, 32, 0.25, 12))
    flat('GRAVEL', colorize('#9b968c', 0.2, 128, 128, 16, 0.35, 13))
    flat('CONCRET', colorize('#a8a69e', 0.12, 128, 128, 32, 0.12, 14))
    a = colorize('#3f8a3a', 0.1, 128, 128, 32, 0.1, 15)
    a[64:, :] = colorize('#b2443a', 0.1, 128, 64, 32, 0.1, 16)
    flat('RUBBER', a)
    w = colorize('#3f78a8', 0.25, 128, 128, 32, 0.06, 17)
    n = tnoise(128, 128, 16, 2, 18)
    w[n > 0.62] = w[n > 0.62] * 1.25
    flat('WATER', w)
    flat('POND', colorize('#3f5f52', 0.25, 128, 128, 32, 0.06, 19))
    a = colorize('#8a8077', 0.2, 128, 128, 16, 0.4, 20)
    flat('BALLAST', a)
    a = colorize('#8a6a48', 0.12, 128, 128, 32, 0.1, 23)
    for i in range(0, 128, 16):
        a[:, i:i + 1] *= 0.6
    flat('WOODFL', a)
    roof_tiles('ROOFR1', '#b5452c', 31)
    roof_tiles('ROOFR2', '#c0532f', 32)
    roof_tiles('ROOFR3', '#a63d28', 33)
    roof_tiles('ROOFBR', '#6b3f2f', 34)
    roof_tiles('ROOFGR', '#5a5e64', 35)
    roof_tiles('ROOFDK', '#3a4045', 36, row=8, col=8)
    roof_tiles('ROOFMT', '#7c7f82', 37, metal=True)
    flat('ROOFFL', colorize('#8d8781', 0.15, 128, 128, 16, 0.25, 38))


# ---------------------------------------------------------------------------------
# SPRITY (stromy)
# ---------------------------------------------------------------------------------
def blob_tree(name, w, h, crown, trunk_h, seed, fruit=False, bush=False):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 4))
    cx = w / 2
    if not bush:
        tw = max(3, w // 12)
        a[h - trunk_h - 10:h, int(cx - tw / 2):int(cx + tw / 2)] = [88, 66, 44, 255]
        a[h - trunk_h - 10:h, int(cx - tw / 2):int(cx - tw / 2) + 1, :3] *= 0.7
    # koruna = několik koulí
    top = 0
    cy = (h - trunk_h) * 0.5 if not bush else h * 0.55
    rx, ry = w * 0.46, (h - trunk_h) * 0.48 if not bush else h * 0.45
    yy, xx = np.mgrid[0:h, 0:w]
    mask = np.zeros((h, w), bool)
    for _ in range(14):
        bx = cx + rng.uniform(-0.6, 0.6) * rx
        by = cy + rng.uniform(-0.6, 0.6) * ry
        br = rng.uniform(0.35, 0.55) * min(rx, ry) * 1.3
        mask |= ((xx - bx) ** 2 + ((yy - by) * 1.0) ** 2) < br * br
    mask &= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 < 1.0
    n = tnoise(w, h, 4, 2, seed)
    # světlo zleva shora
    light = 1.15 - 0.55 * ((xx - cx) / rx * 0.5 + (yy - cy) / ry * 0.7 + 0.5) + (n - 0.5) * 0.6
    base = hexc(crown)
    col = base[None, None, :] * light[:, :, None]
    # zubatý okraj
    edge = rng.random((h, w)) < 0.25
    m2 = mask.copy()
    m2[1:-1, 1:-1] &= ~(edge[1:-1, 1:-1] & ~(mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:]))
    a[m2, :3] = col[m2]
    a[m2, 3] = 255
    if fruit:
        for _ in range(int(w * h / 90)):
            x, y = rng.integers(0, w), rng.integers(0, h)
            if m2[y, x]:
                a[y, x, :3] = [200, 40, 30] if rng.random() < 0.6 else [235, 200, 60]
    a[:, :, :3] = posterize(a[:, :, :3], 32)
    save(a, os.path.join(OUT, 'sprites', name + 'A0.png'), grab=(w // 2, h - 2))


def conifer(name, w, h, seed):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 4))
    cx = w / 2
    a[h - 14:h, int(cx - 2):int(cx + 2)] = [80, 58, 40, 255]
    tiers = 6
    for t in range(tiers):
        y0 = int(t * (h - 14) / tiers * 0.85)
        y1 = int(y0 + (h - 14) / tiers * 1.6)
        for y in range(y0, min(y1, h - 10)):
            f = (y - y0) / max(1, (y1 - y0))
            half = (0.15 + 0.85 * (t + 1) / tiers) * (w / 2 - 1) * f
            x0, x1 = int(cx - half), int(cx + half)
            for x in range(x0, x1 + 1):
                sh = 0.75 + 0.5 * (1 - (x - x0) / max(1, (x1 - x0))) * 0.8 - 0.25 * f + rng.uniform(-0.08, 0.08)
                a[y, x] = [*(hexc('#2f5a32') * sh), 255]
    a[:, :, :3] = posterize(a[:, :, :3], 32)
    save(a, os.path.join(OUT, 'sprites', name + 'A0.png'), grab=(w // 2, h - 2))


def make_sprites():
    blob_tree('TRE0', 84, 112, '#4f7f36', 34, 51)            # listnatý (zahrady, aleje)
    blob_tree('TRE1', 96, 136, '#3f6c2e', 44, 52)            # listnatý v lese
    blob_tree('TRE2', 72, 72, '#5f8f3e', 22, 53, fruit=True)  # ovocný
    blob_tree('TRE3', 56, 36, '#557f3a', 0, 54, bush=True)   # keř
    conifer('TRE4', 56, 150, 55)                             # jehličnan


def make_sky():
    w, h = 1024, 256
    yy = np.arange(h)[:, None] / h
    top, bot = hexc('#5f8fc8'), hexc('#d4e2ea')
    a = top[None, None, :] * (1 - yy[:, :, None]) + bot[None, None, :] * yy[:, :, None]
    a = np.repeat(a, w, axis=1)
    n = tnoise(w, h, 64, 4, 77)
    cl = np.clip((n - 0.55) * 4.0, 0, 1) * np.clip(1.2 - yy * 1.1, 0, 1)
    a = a * (1 - cl[:, :, None]) + np.array([248, 248, 250])[None, None, :] * cl[:, :, None]
    save(posterize(a, 40), os.path.join(OUT, 'textures', 'SUMSKY.png'))


def main():
    # domy: barvy omítek z HANDOFF.md
    cols = ['#f6f3ec', '#f1e8d2', '#f3e2b8', '#f2d8c4', '#e7ebe6', '#f5ebca']
    for i, c in enumerate(cols):
        plaster_wall('WALL%d' % (i + 1), c, seed=100 + i)
    plaster_wall('GARAGEW', '#e4ddcf', win=False, h=96, seed=120)
    plaster_wall('OUWALL', '#f2a183', h=100, wins=2, seed=121, win_h=48)
    plaster_wall('KDWALL', '#ecdcbc', h=100, wins=1, seed=122, win_h=48)
    plaster_wall('ZSWALL', '#f5cf4c', h=109, wins=2, seed=123, win_h=56)
    plaster_wall('MSWALL', '#f6d94a', h=96, wins=2, seed=124)
    plaster_wall('MILLW', '#cdc8bc', h=102, wins=1, seed=125)
    plaster_wall('CHALUPA', '#f8f6f0', h=96, wins=1, seed=126, win_h=36)
    church_wall()
    tower_wall()
    farm_wall()
    concrete_wall()
    horizon()
    make_flats()
    make_sprites()
    make_sky()
    print('textury hotové:', OUT)


if __name__ == '__main__':
    main()
