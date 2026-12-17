#!/usr/bin/env python3
"""
Retro textury pro Šumice ve stylu Doomu (1993).

Všechno se kreslí "jako pixel art" a nakonec převede do palety Doomu (PLAYPAL z Freedoomu,
tools/playpal.npy) bez ditheringu. Doomovský vzhled dělají:
  - omezená paleta a výrazný kontrast,
  - plastické hrany (světlo vlevo nahoře, stín vpravo dole), tmavé obrysy,
  - špína, praskliny, šmouhy pod okny, opadaná omítka s cihlami,
  - podlahy 64 x 64, sprity s tmavým obrysem.
Měřítko: 1 texel = 1 jednotka Doomu = 1/32 m.

Výstup: build/pk3/textures, flats, sprites (+ ANIMDEFS pro vodu).
Tohle jsou provizorní textury; později je doplní fotky fasád ze Šumic.
"""
import os, math, struct
import numpy as np
from PIL import Image, PngImagePlugin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'pk3')
PAL = np.load(os.path.join(ROOT, 'tools', 'playpal.npy')).astype(np.float64)
# průhledná a speciální barvy palety (azurová 247 apod.) do kvantizace nepouštíme
PAL_OK = np.ones(256, bool)
PAL_OK[[0, 247, 250, 251, 252, 253, 254, 255]] = False
PAL_OK[[1, 2, 3]] = True
W8 = np.array([0.35, 0.45, 0.20]) * 3   # váhy barev (vnímání jasu)


def hexc(s):
    s = s.lstrip('#')
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float64)


def quant(img):
    """převod do palety Doomu, bez ditheringu"""
    sh = img.shape
    px = np.clip(img.reshape(-1, 3), 0, 255)
    cand = PAL[PAL_OK]
    out = np.empty_like(px)
    for i in range(0, len(px), 65536):
        blk = px[i:i + 65536]
        d = (((blk[:, None, :] - cand[None, :, :]) ** 2) * W8).sum(axis=2)
        out[i:i + 65536] = cand[d.argmin(axis=1)]
    return out.reshape(sh)


def save(img, path, alpha=None, grab=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rgb = quant(img).astype(np.uint8)
    if alpha is not None:
        arr = np.dstack([rgb, (alpha > 0).astype(np.uint8) * 255])
        im = Image.fromarray(arr, 'RGBA')
    else:
        im = Image.fromarray(rgb, 'RGB')
    info = None
    if grab is not None:
        info = PngImagePlugin.PngInfo()
        info.add(b'grAb', struct.pack('>ii', *grab))
    im.save(path, pnginfo=info)


# ---------------------------------------------------------------------------------
# šum a nástroje
# ---------------------------------------------------------------------------------
def vnoise(w, h, cell, seed):
    """dlaždicový value noise 0..1"""
    rng = np.random.default_rng(seed)
    cw, ch = max(1, w // cell), max(1, h // cell)
    g = rng.random((ch, cw))
    ys = np.arange(h) * ch / h
    xs = np.arange(w) * cw / w
    y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
    ty = (ys - y0)[:, None]; tx = (xs - x0)[None, :]
    ty = ty * ty * (3 - 2 * ty); tx = tx * tx * (3 - 2 * tx)
    y1 = (y0 + 1) % ch; x1 = (x0 + 1) % cw
    a = g[y0][:, x0]; b = g[y0][:, x1]; c = g[y1][:, x0]; d = g[y1][:, x1]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def fbm(w, h, cell, seed, oct=3):
    out = np.zeros((h, w)); amp = 1; tot = 0
    for o in range(oct):
        out += amp * vnoise(w, h, max(1, cell >> o), seed + o * 101)
        tot += amp; amp *= 0.5
    return out / tot


def grit(w, h, seed, amt=0.16, big=0.18, cell=16):
    """doomovská "zrnitost": středně velké skvrny + jednotlivé pixely"""
    rng = np.random.default_rng(seed)
    f = 1 + (fbm(w, h, cell, seed) - 0.5) * big * 2
    f += (rng.random((h, w)) - 0.5) * amt
    # shluky tmavších pixelů
    f -= (rng.random((h, w)) < 0.04) * amt * 1.2
    return f


def base(color, w, h, seed, amt=0.16, big=0.18, cell=16):
    return hexc(color)[None, None, :] * grit(w, h, seed, amt, big, cell)[:, :, None]


def shade(a, y0, y1, x0, x1, f):
    a[max(0, y0):y1, max(0, x0):x1] *= f


def bevel_rect(a, x, y, w, h, lit=1.3, dark=0.55, th=1):
    """plastický rámeček: světlo nahoře a vlevo, stín dole a vpravo"""
    a[y:y + th, x:x + w] *= lit
    a[y:y + h, x:x + th] *= lit
    a[y + h - th:y + h, x:x + w] *= dark
    a[y:y + h, x + w - th:x + w] *= dark


def fill(a, x, y, w, h, color, seed, amt=0.12, big=0.1, cell=8):
    hh, ww = a[y:y + h, x:x + w].shape[:2]
    a[y:y + hh, x:x + ww] = base(color, ww, hh, seed, amt, big, cell)


def crack(a, rng, x, y, length, dx=0):
    """prasklina: tmavá čára se světlým okrajem"""
    h, w = a.shape[:2]
    for _ in range(length):
        if 0 <= y < h - 1 and 0 <= x < w - 1:
            a[y, x] *= 0.45
            a[y, x + 1] *= 1.15
        y += 1
        x += rng.integers(-1, 2) + dx
        x %= w


def drip(a, rng, x, y, length, f=0.8):
    """šmouha stékající dolů"""
    h, w = a.shape[:2]
    for k in range(length):
        yy = y + k
        if yy >= h:
            break
        t = 1 - k / length
        a[yy, x % w] *= 1 - (1 - f) * t
        if rng.random() < 0.5:
            a[yy, (x + 1) % w] *= 1 - (1 - f) * t * 0.6


def bricks(a, x, y, w, h, seed, color='#8c4a32'):
    """odkryté cihly pod opadanou omítkou"""
    rng = np.random.default_rng(seed)
    region = np.zeros((h, w, 3))
    for j in range(0, h, 5):
        off = 0 if (j // 5) % 2 == 0 else 5
        for i in range(-off, w, 10):
            c = hexc(color) * rng.uniform(0.75, 1.15)
            region[j:j + 4, max(0, i):max(0, i + 9)] = c
            region[j:j + 1, max(0, i):max(0, i + 9)] *= 1.25
            region[j + 3:j + 4, max(0, i):max(0, i + 9)] *= 0.7
        region[j + 4:j + 5, :] = hexc('#6e665a')
    return region


def plaster_damage(a, seed, n=1, shape_cell=10):
    """opadaná omítka: nepravidelná skvrna s cihlami a tmavým okrajem"""
    rng = np.random.default_rng(seed)
    h, w = a.shape[:2]
    for k in range(n):
        cx, cy = rng.integers(10, w - 10), rng.integers(h // 2, h - 6)
        rw, rh = rng.integers(8, 18), rng.integers(5, 10)
        yy, xx = np.mgrid[0:h, 0:w]
        nz = vnoise(w, h, 4, seed + k) * 0.8
        m = (((xx - cx) / rw) ** 2 + ((yy - cy) / rh) ** 2) < 0.6 + nz
        if not m.any():
            continue
        br = bricks(a, 0, 0, w, h, seed + 10 + k)
        edge = m & ~np.roll(m, 1, 0) | m & ~np.roll(m, 1, 1)
        edge2 = m & ~np.roll(m, -1, 0) | m & ~np.roll(m, -1, 1)
        a[m] = br[m]
        a[edge] *= 0.45          # stín pod hranou omítky
        a[edge2] *= 1.0
        # světlá hrana omítky kolem
        ring = (~m) & (np.roll(m, -1, 0) | np.roll(m, -1, 1))
        a[ring] *= 1.25


# ---------------------------------------------------------------------------------
# STĚNY
# ---------------------------------------------------------------------------------
GLASS = '#1c2430'
FRAME = '#d8d4c8'


def window(a, x, y, w, h, seed, frame=FRAME, glass=GLASS, cross=True, arch=False):
    rng = np.random.default_rng(seed)
    # zapuštění (ostění): tmavý okraj vlevo a nahoře
    shade(a, y - 2, y + h + 1, x - 2, x + w + 2, 0.62)
    # rám
    fill(a, x, y, w, h, frame, seed, 0.08, 0.05)
    bevel_rect(a, x, y, w, h, 1.18, 0.6)
    # sklo
    gx, gy, gw, gh = x + 3, y + 3, w - 6, h - 6
    g = base(glass, gw, gh, seed + 1, 0.10, 0.1, 4)
    for j in range(gh):
        g[j] *= 1.35 - 0.6 * j / gh
    # odlesky: dvě šikmé čáry
    for k in range(0, gw + gh, 1):
        for d in (0, 1):
            xx = k - (gh - 1 - (k % gh)) if False else None
    for s0 in (gw // 3, gw // 3 + 5):
        for j in range(gh):
            i = s0 - j // 2
            if 0 <= i < gw:
                g[j, i] = g[j, i] * 1.9 + 20
    a[gy:gy + gh, gx:gx + gw] = g
    shade(a, gy, gy + 1, gx, gx + gw, 0.5)          # stín rámu na skle
    shade(a, gy, gy + gh, gx, gx + 1, 0.5)
    if cross:
        mx = x + w // 2 - 1
        a[gy:gy + gh, mx:mx + 2] = hexc(frame)
        a[gy:gy + gh, mx + 1] *= 0.7
        my = gy + gh // 3
        a[my:my + 2, gx:gx + gw] = hexc(frame)
        a[my + 1, gx:gx + gw] *= 0.7
    # parapet a šmouhy pod ním
    sy = y + h
    a[sy:sy + 3, x - 3:x + w + 3] = hexc('#b8b4aa')
    a[sy:sy + 1, x - 3:x + w + 3] *= 1.25
    a[sy + 2:sy + 3, x - 3:x + w + 3] *= 0.55
    a[sy + 3:sy + 4, x - 2:x + w + 2] *= 0.7
    for k in range(rng.integers(2, 5)):
        drip(a, rng, x + rng.integers(0, w), sy + 4, rng.integers(6, 18), 0.78)


def wall_plaster(name, color, h=96, w=128, wins=1, seed=0, win_h=42, win_w=34, damage=1, bottom_dirt=True):
    rng = np.random.default_rng(seed)
    a = base(color, w, h, seed, 0.07, 0.08, 16)
    # velké skvrny (vlhkost) a stékání od střechy
    blot = fbm(w, h, 32, seed + 5)
    a *= (1 - 0.18 * np.clip((blot - 0.55) * 3, 0, 1))[:, :, None]
    for k in range(6):
        drip(a, rng, rng.integers(0, w), 0, rng.integers(10, 40), 0.85)
    # římsa nahoře
    a[0:3] *= 1.12
    a[3:4] *= 0.6
    if bottom_dirt:
        for j in range(h - 10, h):
            a[j] *= 1 - 0.25 * (j - (h - 10)) / 10
    for k in range(damage):
        plaster_damage(a, seed + 50 + k)
    gap = w / max(1, wins)
    for k in range(wins):
        x = int(gap * k + gap / 2 - win_w / 2)
        window(a, x, 14, win_w, win_h, seed + 7 + k)
    for k in range(3):
        crack(a, rng, rng.integers(0, w), rng.integers(0, h // 2), rng.integers(6, 20))
    save(a, os.path.join(OUT, 'textures', name + '.png'))


def wall_garage():
    w, h = 128, 96
    a = base('#cfc6b4', w, h, 120, 0.14, 0.16)
    rng = np.random.default_rng(120)
    for k in range(5):
        drip(a, rng, rng.integers(0, w), 0, rng.integers(10, 40), 0.85)
    # rolovací vrata
    x, y, dw, dh = 24, 22, 80, 74
    shade(a, y - 3, h, x - 3, x + dw + 3, 0.55)
    door = base('#7d7e7a', dw, dh, 121, 0.08, 0.1, 8)
    for j in range(0, dh, 4):
        door[j] *= 1.3
        door[j + 3:j + 4] *= 0.55
    a[y:y + dh, x:x + dw] = door
    for k in range(6):
        drip(a, rng, x + rng.integers(0, dw), y + rng.integers(0, 30), rng.integers(8, 30), 0.7)  # rez
    a[y:y + dh, x:x + dw] = a[y:y + dh, x:x + dw] * np.array([1.0, 0.92, 0.82])
    a[0:3] *= 1.12; a[3:4] *= 0.6
    save(a, os.path.join(OUT, 'textures', 'GARAGEW.png'))


def church_wall():
    w, h = 136, 320
    rng = np.random.default_rng(11)
    a = base('#e0c850', w, h, 11, 0.08, 0.1)
    for k in range(8):
        drip(a, rng, rng.integers(0, w), 20, rng.integers(20, 80), 0.86)
    white = '#ece8dc'
    # římsa (profil)
    fill(a, 0, 0, w, 18, white, 12, 0.08, 0.06)
    a[0:2] *= 1.2; a[6:8] *= 0.7; a[8:10] *= 1.15; a[16:18] *= 0.5; a[18:21] *= 0.6
    # lizény po stranách
    for x0 in (0, w - 10):
        fill(a, x0, 18, 10, h - 34, white, 13 + x0, 0.08, 0.06)
        a[18:h - 16, x0:x0 + 1] *= 1.2
        a[18:h - 16, x0 + 9:x0 + 10] *= 0.55
    # sokl
    fill(a, 0, h - 16, w, 16, '#9a8e78', 14, 0.18, 0.14)
    a[h - 16:h - 15] *= 1.25
    for i in range(0, w, 24):
        a[h - 16:h, i:i + 1] *= 0.6
    # vysoké okno s obloukem a olověným rastrem
    x, y, ww, wh = 47, 56, 42, 132
    r = ww / 2
    yy, xx = np.mgrid[0:h, 0:w]
    cxw = x + r
    top = y + r - np.sqrt(np.clip(r * r - (xx - cxw) ** 2, 0, None))
    outer = (xx >= x - 5) & (xx < x + ww + 5) & (yy < y + wh + 5) & (yy >= top - 5) & (np.abs(xx - cxw) <= r + 5)
    inner = (xx >= x) & (xx < x + ww) & (yy < y + wh) & (yy >= top) & (np.abs(xx - cxw) <= r)
    a[outer] = hexc(white) * 0.95
    a[outer & (xx < cxw)] *= 1.12
    a[outer & (xx > cxw)] *= 0.8
    gl = base('#22303c', w, h, 15, 0.12, 0.1, 4)
    gl *= (1.4 - 0.7 * (yy - y) / wh)[:, :, None].clip(0.6, 1.6)
    a[inner] = gl[inner]
    lead = inner & (((xx - x) % 10 == 0) | ((yy - y) % 12 == 0))
    a[lead] = hexc('#4a4a44')
    a[inner & ((xx - x) % 10 == 1)] *= 1.0
    a[inner & ((yy - y) % 12 == 1) & ((xx - x) % 3 == 0)] *= 1.6
    # stín ostění
    a[inner & (xx < x + 3)] *= 0.55
    a[inner & (yy < top + 3)] *= 0.6
    a[y + wh + 5:y + wh + 9, x - 6:x + ww + 6] = hexc(white) * 0.9
    a[y + wh + 8:y + wh + 9, x - 6:x + ww + 6] *= 0.5
    for k in range(4):
        drip(a, rng, x + rng.integers(0, ww), y + wh + 9, rng.integers(10, 30), 0.75)
    for k in range(4):
        crack(a, rng, rng.integers(12, w - 12), rng.integers(30, h - 60), rng.integers(10, 30))
    plaster_damage(a, 16, 2)
    save(a, os.path.join(OUT, 'textures', 'CHURCHW.png'))


def tower_wall():
    w, h = 192, 736   # 6 m x 23 m
    rng = np.random.default_rng(12)
    a = base('#e0c850', w, h, 21, 0.08, 0.1)
    white = '#ece8dc'
    for k in range(14):
        drip(a, rng, rng.integers(0, w), rng.integers(0, h - 100), rng.integers(20, 90), 0.86)
    fill(a, 0, 0, w, 16, white, 22, 0.08, 0.06)
    a[0:2] *= 1.2; a[6:8] *= 0.7; a[14:16] *= 0.5; a[16:19] *= 0.6
    for x0 in (0, w - 12):
        fill(a, x0, 16, 12, h - 34, white, 23 + x0, 0.08, 0.06)
        a[16:h - 18, x0:x0 + 1] *= 1.2
        a[16:h - 18, x0 + 11:x0 + 12] *= 0.55
    # hodiny
    cy, cx, r = 82, w // 2, 30
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    a[d < r + 5] = hexc(white) * 0.85
    a[(d < r + 5) & (yy < cy)] *= 1.15
    a[(d >= r + 3) & (d < r + 5) & (yy > cy)] *= 0.5
    face = d < r
    a[face] = base('#f0ece0', w, h, 24, 0.06, 0.04)[face]
    a[(d > r - 2) & face] = hexc('#202020')
    for k in range(12):
        ang = k * math.pi / 6
        for t in range(r - 8, r - 3):
            a[int(round(cy + t * math.sin(ang))), int(round(cx + t * math.cos(ang)))] = hexc('#202020')
    for t in range(0, 20):
        a[cy - t, cx - 1:cx + 1] = hexc('#181818')
    for t in range(0, 15):
        a[cy + t // 2, cx + t:cx + t + 2] = hexc('#181818')
    # zvonice: dvojité okno s žaluziemi
    for x0 in (66, 102):
        ww, wh, y0 = 24, 76, 150
        top = y0 + 12 - np.sqrt(np.clip(144 - (xx - (x0 + 12)) ** 2, 0, None))
        m = (xx >= x0) & (xx < x0 + ww) & (yy >= top) & (yy < y0 + wh)
        a[m] = hexc('#2a2420')
        lam = m & ((yy - y0) % 6 < 2)
        a[lam] = hexc('#5a4a3a')
        a[m & ((yy - y0) % 6 == 0)] *= 1.3
        a[m & (xx < x0 + 3)] *= 0.5
    a[228:233, 60:132] = hexc(white) * 0.9
    a[232:233, 60:132] *= 0.5
    # římsa ve výšce lodi (13 m pod vrcholem)
    fill(a, 0, 408, w, 12, white, 25, 0.08, 0.06)
    a[408:410] *= 1.2; a[418:420] *= 0.5; a[420:423] *= 0.6
    # okno nad portálem
    window(a, 80, 470, 32, 64, 26, frame=white, glass='#22303c')
    # portál
    fill(a, 64, h - 150, 64, 132, white, 27, 0.08, 0.06)
    bevel_rect(a, 64, h - 150, 64, 132, 1.2, 0.55, 2)
    door = base('#6a4428', 48, 120, 28, 0.12, 0.12, 4)
    for i in range(0, 48, 8):
        door[:, i:i + 1] *= 0.55
        door[:, i + 1:i + 2] *= 1.2
    door[:, 23:25] *= 0.4
    a[h - 138:h - 18, 72:120] = door
    shade(a, h - 138, h - 135, 72, 120, 0.45)
    fill(a, 0, h - 18, w, 18, '#9a8e78', 29, 0.18, 0.14)
    a[h - 18:h - 17] *= 1.25
    for k in range(5):
        crack(a, rng, rng.integers(14, w - 14), rng.integers(250, 560), rng.integers(10, 40))
    plaster_damage(a, 30, 2)
    save(a, os.path.join(OUT, 'textures', 'CHTOWER.png'))


def farm_wall():
    w, h = 128, 128
    rng = np.random.default_rng(31)
    a = base('#a8a296', w, h, 31, 0.18, 0.14)
    for j in range(48, h, 16):
        off = 0 if (j // 16) % 2 == 0 else 16
        for i in range(-off, w, 32):
            x0 = max(0, i)
            blk = a[j:j + 16, x0:i + 32]
            blk *= rng.uniform(0.9, 1.08)
            a[j:j + 1, x0:i + 32] *= 1.25
            a[j + 15:j + 16, x0:i + 32] *= 0.5
            a[j:j + 16, x0:x0 + 1] *= 1.2
            a[j:j + 16, min(w - 1, i + 31):min(w, i + 32)] *= 0.5
    # plech s rzí nahoře
    a[0:48] = base('#8a8c88', w, 48, 32, 0.1, 0.12)
    for i in range(0, w, 8):
        a[0:48, i:i + 2] *= 1.25
        a[0:48, i + 5:i + 7] *= 0.6
    for k in range(10):
        x = rng.integers(0, w)
        for yy in range(rng.integers(0, 10), rng.integers(20, 70)):
            if yy < h:
                a[yy, x] = a[yy, x] * 0.7 + hexc('#8a4a1c') * 0.3
    a[46:48] *= 0.5
    for k in range(4):
        crack(a, rng, rng.integers(0, w), rng.integers(50, 100), rng.integers(8, 20))
    save(a, os.path.join(OUT, 'textures', 'FARMW.png'))


def concrete_wall():
    w, h = 128, 64
    rng = np.random.default_rng(41)
    a = base('#8e8a80', w, h, 41, 0.2, 0.18)
    a[0:4] = base('#aaa69c', w, 4, 42)
    a[0:1] *= 1.25; a[3:4] *= 0.5
    for i in range(0, w, 64):
        a[4:, i:i + 1] *= 0.5; a[4:, i + 1:i + 2] *= 1.2
    for k in range(8):
        drip(a, rng, rng.integers(0, w), 4, rng.integers(10, 50), 0.7)
    save(a, os.path.join(OUT, 'textures', 'CONCWAL.png'))


# ---------------------------------------------------------------------------------
# PODLAHY 64 x 64
# ---------------------------------------------------------------------------------
def flat(name, a):
    save(a, os.path.join(OUT, 'flats', name + '.png'))


def grass(name, c1, c2, seed, flowers=0, dry=0.0):
    rng = np.random.default_rng(seed)
    w = h = 64
    a = base(c1, w, h, seed, 0.10, 0.22, 16)
    m = fbm(w, h, 16, seed + 3) > 0.55
    a[m] = base(c2, w, h, seed + 4, 0.22, 0.2, 8)[m]
    # stébla: světlý pixel nad tmavým
    for _ in range(90):
        x, y = rng.integers(0, w), rng.integers(1, h)
        a[y, x] *= 0.6
        a[y - 1, x] *= 1.35
    if dry:
        m2 = fbm(w, h, 8, seed + 9) > 1 - dry
        a[m2] = a[m2] * 0.5 + hexc('#9a8a50') * 0.5
    for _ in range(flowers):
        x, y = rng.integers(0, w), rng.integers(0, h)
        a[y, x] = hexc(['#f0f0e8', '#f0d040', '#d070c0'][rng.integers(0, 3)])
    flat(name, a)


def field(name, c, seed, period=8, crop=None):
    w = h = 64
    a = base(c, w, h, seed, 0.10, 0.16, 16)
    for j in range(h):
        k = j % period
        if k == 0:
            a[j] *= 1.3
        elif k == period - 1:
            a[j] *= 0.6
        elif k == period - 2:
            a[j] *= 0.8
    if crop:
        rng = np.random.default_rng(seed)
        for _ in range(500):
            x, y = rng.integers(0, w), rng.integers(0, h)
            if y % period < period - 2:
                a[y, x] = hexc(crop) * rng.uniform(0.8, 1.2)
    flat(name, a)


def roof(name, c, seed, row=8, col=8, metal=False):
    rng = np.random.default_rng(seed)
    w = h = 64
    a = base(c, w, h, seed, 0.12, 0.12, 16)
    if metal:
        for i in range(0, w, 8):
            a[:, i:i + 2] *= 1.3
            a[:, i + 2:i + 3] *= 1.1
            a[:, i + 5:i + 7] *= 0.6
        for k in range(10):
            x = rng.integers(0, w)
            for y in range(rng.integers(0, 64), 64):
                a[y, x] = a[y, x] * 0.7 + hexc('#8a4a1c') * 0.3
        flat(name, a)
        return
    for r in range(h // row):
        y0 = r * row
        off = (col // 2) * (r % 2)
        for i in range(-col, w + col, col):
            x0 = i + off
            c_ = rng.uniform(0.82, 1.12)
            for j in range(row):
                f = (0.7 + 0.5 * j / row) * c_
                xs = slice(max(0, x0), min(w, x0 + col))
                a[y0 + j, xs] *= f
            if 0 <= x0 < w:
                a[y0:y0 + row, x0] *= 0.55
            if 0 <= x0 + 1 < w:
                a[y0:y0 + row, x0 + 1] *= 1.15
        a[y0 + row - 1] *= 1.35   # spodní hrana tašky na světle
        a[y0] *= 0.5              # stín od tašky nad
    # mech a šmouhy
    for _ in range(40):
        x, y = rng.integers(0, w), rng.integers(0, h)
        a[y, x] = a[y, x] * 0.5 + hexc('#5a6a2a') * 0.5
    flat(name, a)


def asphalt(name, c, seed, cracks=3):
    rng = np.random.default_rng(seed)
    w = h = 64
    a = base(c, w, h, seed, 0.14, 0.14, 16)
    for _ in range(150):
        x, y = rng.integers(0, w), rng.integers(0, h)
        a[y, x] *= rng.choice([0.6, 1.4])
    for _ in range(cracks):
        x, y = rng.integers(0, w), 0
        for k in range(rng.integers(20, 60)):
            a[y % h, x % w] *= 0.45
            y += 1; x += rng.integers(-1, 2)
    # záplata
    x0, y0 = rng.integers(0, 40), rng.integers(0, 40)
    a[y0:y0 + 18, x0:x0 + 22] *= 0.82
    bevel_rect(a, x0, y0, 22, 18, 1.1, 0.7)
    flat(name, a)


def pavers(name, c, seed):
    rng = np.random.default_rng(seed)
    w = h = 64
    a = base(c, w, h, seed, 0.12, 0.12, 16)
    for j in range(0, h, 8):
        off = 0 if (j // 8) % 2 == 0 else 8
        for i in range(-off, w, 16):
            xs = slice(max(0, i), min(w, i + 16))
            a[j:j + 8, xs] *= rng.uniform(0.85, 1.12)
            a[j:j + 1, xs] *= 1.25
            a[j + 7:j + 8, xs] *= 0.5
            if i >= 0:
                a[j:j + 8, i:i + 1] *= 1.2
            if 0 <= i + 15 < w:
                a[j:j + 8, i + 15:i + 16] *= 0.55
    flat(name, a)


def pebbles(name, c, seed, n=180, size=(1, 3)):
    rng = np.random.default_rng(seed)
    w = h = 64
    a = base(c, w, h, seed, 0.12, 0.2, 16)
    for _ in range(n):
        x, y = rng.integers(0, w - 4), rng.integers(0, h - 4)
        s = rng.integers(*size)
        col = a[y, x] * rng.uniform(0.9, 1.3)
        a[y:y + s + 1, x:x + s + 1] = col
        a[y:y + 1, x:x + s + 1] *= 1.25
        a[y + s + 1:y + s + 2, x:x + s + 2] *= 0.5
        a[y:y + s + 1, x + s + 1:x + s + 2] *= 0.6
    flat(name, a)


def slabs(name, c, seed, size=32):
    w = h = 64
    a = base(c, w, h, seed, 0.18, 0.16, 16)
    rng = np.random.default_rng(seed)
    for j in range(0, h, size):
        for i in range(0, w, size):
            a[j:j + size, i:i + size] *= rng.uniform(0.9, 1.08)
            bevel_rect(a, i, j, size, size, 1.2, 0.55)
    for _ in range(3):
        crack(a, rng, rng.integers(0, w), rng.integers(0, 30), rng.integers(8, 30))
    flat(name, a)


def water(name, c, seed, frame, light='#7aa8d8'):
    w = h = 64
    ph = frame * math.pi / 2
    yy, xx = np.mgrid[0:h, 0:w]
    v = np.sin((xx + 6 * np.sin((yy * 2 * math.pi / 64) * 2 + ph)) * 2 * math.pi / 32) * \
        np.sin((yy + 6 * np.sin((xx * 2 * math.pi / 64) * 2 + ph)) * 2 * math.pi / 32)
    a = hexc(c)[None, None, :] * (1 + 0.18 * v)[:, :, None]
    a[v > 0.75] = hexc(light)
    flat(name, a)


def make_flats():
    grass('GRASS1', '#4a7a2c', '#38601f', 1, 0)
    grass('GRASS2', '#5e8a34', '#4a7a2c', 2, 30)
    grass('FOREST', '#34501f', '#4a3a24', 3, 0, dry=0.3)
    field('FIELD1', '#7a5a38', 4)                       # zoraná půda
    field('FIELD2', '#b09a50', 5, 6, crop='#d0b860')    # obilí
    field('FIELD3', '#6a7a34', 6, 8, crop='#7a9a3a')    # mladé osení
    field('FIELD4', '#a08a5a', 7, 5)                    # strniště
    a = base('#3e7a2e', 64, 64, 8, 0.18, 0.16)
    a[:, :32] *= 1.12
    flat('PITCH', a)
    pebbles('CLAY', '#b0583a', 9, 60, (1, 2))
    asphalt('ASPHALT', '#5c5a56', 10)
    pavers('PAVING', '#8e867a', 11)
    pebbles('DIRT', '#8a7050', 12, 90)
    pebbles('GRAVEL', '#8a857a', 13, 260)
    slabs('CONCRET', '#8e8c84', 14)
    a = base('#3a7a34', 64, 64, 15, 0.12, 0.1)
    a[32:] = base('#9a3a30', 64, 32, 16, 0.12, 0.1)
    flat('RUBBER', a)
    for f in range(4):
        water('WATER' if f == 0 else 'WATER%d' % (f + 1), '#2c5a8a', 17, f)
    water('POND', '#2e4a36', 19, 0, light='#4e6a4a')
    pebbles('BALLAST', '#6e665c', 20, 320, (1, 3))
    a = base('#7a5a3a', 64, 64, 23, 0.14, 0.1)
    for i in range(0, 64, 16):
        a[:, i:i + 1] *= 0.5; a[:, i + 1:i + 2] *= 1.2
    flat('WOODFL', a)
    roof('ROOFR1', '#a8402a', 31)
    roof('ROOFR2', '#b04c2c', 32)
    roof('ROOFR3', '#963624', 33)
    roof('ROOFBR', '#6a3e2a', 34)
    roof('ROOFGR', '#585c60', 35)
    roof('ROOFDK', '#3c4044', 36, row=6, col=6)
    roof('ROOFMT', '#74787a', 37, metal=True)
    pebbles('ROOFFL', '#6e6a66', 38, 200, (1, 2))


def make_animdefs():
    txt = ('// voda v řece se vlní\n'
           'flat WATER\n\tpic WATER tics 8\n\tpic WATER2 tics 8\n\tpic WATER3 tics 8\n\tpic WATER4 tics 8\n')
    with open(os.path.join(OUT, 'ANIMDEFS.txt'), 'w') as f:
        f.write(txt)


# ---------------------------------------------------------------------------------
# SPRITY: stromy s tmavým obrysem
# ---------------------------------------------------------------------------------
def outline(mask):
    m = mask
    o = np.zeros_like(m)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        o |= np.roll(np.roll(m, dy, 0), dx, 1)
    return o & ~m


def leafy_tree(name, w, h, crown_h, seed, c='#4a7a2c', fruit=False, bush=False):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3))
    m = np.zeros((h, w), bool)
    yy, xx = np.mgrid[0:h, 0:w]
    cx = w / 2
    # kmen a větve
    if not bush:
        tw = max(4, w // 10)
        trunk = (np.abs(xx - cx) < tw / 2 + (yy - (h - 1)) * -0.02) & (yy > crown_h * 0.55)
        bark = base('#5a3e26', w, h, seed + 1, 0.2, 0.2, 4)
        bark[(xx - int(cx - tw / 2)) % 3 == 0] *= 0.7
        bark[xx < cx - tw / 4] *= 1.25
        a[trunk] = bark[trunk]
        m |= trunk
        for k in range(3):   # větve do koruny
            x, y = cx, crown_h * 0.75
            dx = rng.uniform(-1.2, 1.2)
            for t in range(int(crown_h * 0.35)):
                xi, yi = int(x), int(y)
                if 0 <= xi < w - 1 and 0 <= yi < h:
                    a[yi, xi:xi + 2] = hexc('#4a3220')
                    m[yi, xi:xi + 2] = True
                x += dx * 0.5; y -= 1
    # koruna ze shluků listí
    ccy = crown_h * 0.5 if not bush else h * 0.55
    rx, ry = w * 0.46, crown_h * 0.47 if not bush else h * 0.44
    leaves = np.zeros((h, w), bool)
    lum = np.zeros((h, w))
    n = int(w * crown_h / 40) if not bush else 26
    for k in range(n):
        ang = rng.uniform(0, 2 * math.pi)
        rr = math.sqrt(rng.uniform(0, 1))
        bx = cx + math.cos(ang) * rr * rx * 0.85
        by = ccy + math.sin(ang) * rr * ry * 0.85
        br = rng.uniform(3.5, 7.5) * (w / 84)
        d = np.sqrt((xx - bx) ** 2 + (yy - by) ** 2)
        blob = d < br
        # světlo z levého horního rohu uvnitř každého shluku
        l = 1.25 - 0.55 * ((xx - bx) * 0.6 + (yy - by) * 0.8) / br - 0.15 * ((yy - ccy) / ry)
        newp = blob
        lum[newp] = l[newp]
        leaves |= blob
    tex = base(c, w, h, seed + 2, 0.10, 0.12, 4)
    col = tex * lum[:, :, None].clip(0.35, 1.5)
    # díry v koruně (tmavé mezery)
    holes = leaves & (vnoise(w, h, 3, seed + 3) > 0.78)
    col[holes] *= 0.45
    a[leaves] = col[leaves]
    m |= leaves
    if fruit:
        for _ in range(int(w * h / 110)):
            x, y = rng.integers(1, w - 1), rng.integers(1, h - 1)
            if leaves[y, x] and not holes[y, x]:
                a[y, x] = hexc('#c02818') if rng.random() < 0.6 else hexc('#e0c040')
                a[y - 1, x] = a[y, x] * 1.4
    # tmavý obrys
    o = outline(m)
    a[o] = hexc('#14200c')
    m |= o
    save(a, os.path.join(OUT, 'sprites', name + 'A0.png'), alpha=m, grab=(w // 2, h - 2))


def conifer(name, w, h, seed):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3))
    m = np.zeros((h, w), bool)
    cx = w / 2
    tr_ = slice(int(cx - 2), int(cx + 2))
    a[h - 16:h, tr_] = hexc('#4a3220'); m[h - 16:h, tr_] = True
    tex = base('#2e5a2c', w, h, seed, 0.10, 0.12, 4)
    tiers = 7
    for t in range(tiers):
        y0 = int(t * (h - 16) / tiers * 0.86)
        y1 = int(y0 + (h - 16) / tiers * 1.7)
        for y in range(y0, min(y1, h - 12)):
            f = (y - y0) / max(1, (y1 - y0))
            half = (0.12 + 0.88 * (t + 1) / tiers) * (w / 2 - 2) * f
            jag = rng.integers(-1, 2)
            x0, x1 = int(cx - half) + jag, int(cx + half) - jag
            for x in range(max(0, x0), min(w, x1 + 1)):
                s = 1.3 - 0.8 * (x - x0) / max(1, x1 - x0) - 0.35 * f
                if f > 0.85:
                    s *= 0.6
                a[y, x] = tex[y, x] * s
                m[y, x] = True
    o = outline(m)
    a[o] = hexc('#0c180c'); m |= o
    save(a, os.path.join(OUT, 'sprites', name + 'A0.png'), alpha=m, grab=(w // 2, h - 2))


def make_sprites():
    leafy_tree('TRE0', 84, 112, 80, 51)                      # listnatý (zahrady, aleje)
    leafy_tree('TRE1', 96, 136, 96, 52, c='#3e6a26')         # listnatý v lese
    leafy_tree('TRE2', 72, 76, 54, 53, c='#548030', fruit=True)  # ovocný
    leafy_tree('TRE3', 56, 36, 36, 54, c='#4a7030', bush=True)   # keř
    conifer('TRE4', 56, 150, 55)                             # jehličnan


# ---------------------------------------------------------------------------------
# OBLOHA: malovaná, s pásy mraků a lesem na obzoru
# ---------------------------------------------------------------------------------
def make_sky():
    """obloha jen z barev, které paleta má: modrofialové pásy, bílé mraky, les na obzoru"""
    w, h = 1024, 200
    rng = np.random.default_rng(77)
    ramp = [hexc(c) for c in ('#7373ff', '#8f8fff', '#ababff', '#c7c7ff', '#e7e7ff')]
    yy = np.arange(h)[:, None] / h
    a = np.zeros((h, w, 3))
    wob = (fbm(w, h, 32, 80, 2) - 0.5) * 0.12
    t = np.clip(yy * 1.15 + wob, 0, 0.999)
    idx = (t * len(ramp)).astype(int)
    for k, c in enumerate(ramp):
        a[idx == k] = c
    n = fbm(w, h, 64, 78, 3) + 0.3 * fbm(w, h, 16, 79, 2)
    cl = n * np.clip(1.25 - yy * 1.1, 0, 1)
    m = cl > 0.78
    a[m] = hexc('#efefef')
    a[m & (cl < 0.83)] = hexc('#dfdfdf')
    under = m & ~np.roll(m, -3, 0)
    a[under] = hexc('#c7c7c7')
    top_e = m & ~np.roll(m, 2, 0)
    a[top_e] = hexc('#ffffff')
    ridge = (h * 0.90 + 5 * fbm(w, 1, 64, 81)[0] + 3 * fbm(w, 1, 8, 82)[0]).astype(int)
    for x in range(w):
        r = ridge[x] - (rng.integers(0, 4) if rng.random() < 0.5 else 0)
        a[r:, x] = hexc('#8b9f7b') if rng.random() < 0.5 else hexc('#7f977f')   # vzdálený les v oparu
        a[r, x] = hexc('#9fb39f')
    a[int(h * 0.96):, :] = hexc('#6f8f6f')
    save(a, os.path.join(OUT, 'textures', 'SUMSKY.png'))


def main():
    # barvy omítek vybrané přímo z palety Doomu (smetanová, broskvová, šedá, žlutavá)
    cols = ['#ffebdb', '#ffe3d3', '#ffd7bb', '#e7e7e7', '#ffdbc7', '#ebe0a0']
    for i, c in enumerate(cols):
        wall_plaster('WALL%d' % (i + 1), c, seed=100 + i, damage=1 if i % 2 == 0 else 0)
    wall_garage()
    wall_plaster('OUWALL', '#efa373', h=100, wins=2, seed=121, win_h=46, damage=1)
    wall_plaster('KDWALL', '#ffd7bb', h=100, wins=1, seed=122, win_h=46)
    wall_plaster('ZSWALL', '#ebdb57', h=109, wins=2, seed=123, win_h=56, damage=1)
    wall_plaster('MSWALL', '#ebdb57', h=96, wins=2, seed=124)
    wall_plaster('MILLW', '#cbcbcb', h=102, wins=1, seed=125, damage=2)
    wall_plaster('CHALUPA', '#efefef', h=96, wins=1, seed=126, win_h=34, win_w=28, damage=1)
    church_wall()
    tower_wall()
    farm_wall()
    concrete_wall()
    save(np.zeros((64, 64, 3)) + hexc('#24361f'), os.path.join(OUT, 'textures', 'HORIZON.png'))
    make_flats()
    make_animdefs()
    make_sprites()
    make_sky()
    print('textury hotové:', OUT)


if __name__ == '__main__':
    main()
