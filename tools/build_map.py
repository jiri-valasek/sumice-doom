#!/usr/bin/env python3
"""
Šumice → Doom (GZDoom, UDMF).

Z herních dat Šumic (data/map.json + data/heights.bin, převzato z projektu sumice-hra)
vyrobí mapu ve formátu UDMF (TEXTMAP) pro GZDoom.

Postup:
  1. Vrstvy (domy se střechami, mosty, voda, koleje, silnice, chodníky, cesty, plochy)
     se v pořadí priority "vyřežou" tak, aby se nepřekrývaly.
  2. Všechny hranice se sjednotí do rovinné sítě a s pomocnými body (mřížka) se
     triangulují (knihovna triangle).
  3. Každý trojúhelník terénu je jeden sektor se šikmou podlahou (floorplane) podle
     výškopisu. Každá plocha střechy je jeden sektor se šikmou podlahou podle
     tvaru střechy; stěny domů jsou "lower" textury mezi terénem a střechou.

Souřadnice: 1 m = 32 jednotek Doomu, počátek u kostela, osa Y na sever.
"""
import json, math, os, sys, random
import numpy as np
import shapely
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box as sbox
from shapely.ops import unary_union
import triangle as tr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
U = 32.0                      # jednotek Doomu na metr
PREC = 0.05                   # mřížka přesnosti geometrie v metrech

# --- výřez -------------------------------------------------------------------------
CX, CZ = 67.0, 690.0          # počátek = kostel (herní souřadnice sumice-hra)
OUTER = (-880.0, -590.0, 900.0, 600.0)   # celá mapa (X min, Y min, X max, Y max) v m
PLAY = (-830.0, -540.0, 850.0, 550.0)    # kam smí hráč (neviditelná zeď)
STEINER_IN = 12.0              # rozestup pomocných bodů terénu ve vsi (m)
STEINER_OUT = 30.0            # ... dál od vsi
VILLAGE = (-560.0, -330.0, 520.0, 330.0)  # oblast s hustší sítí

SKY_H = 5200                  # výška nebe (jednotky)

# --- textury (jména odpovídají tools/make_textures.py) -----------------------------
AREA_FLAT = {
    'meadow': 'GRASS2', 'grass': 'GRASS1', 'residential': 'GRASS1', 'orchard': 'GRASS2',
    'forest': 'FOREST', 'scrub': 'FOREST', 'farmland': 'FIELD1', 'pitch': 'PITCH',
    'parking': 'ASPHALT', 'farmyard': 'CONCRET', 'playground': 'RUBBER', 'cemetery': 'GRAVEL',
    'pumptrack': 'DIRT', 'water': 'WATER',
}
FIELD_FLATS = ['FIELD1', 'FIELD2', 'FIELD3', 'FIELD4']
HOUSE_WALLS = ['WALL1', 'WALL2', 'WALL3', 'WALL4', 'WALL5', 'WALL6']
ROOF_RED = ['ROOFR1', 'ROOFR2', 'ROOFR3']
ROOF_OTHER = ['ROOFBR', 'ROOFGR']

LANDMARK = {   # st -> (stěna, střecha, typ střechy, výška patra)
    'church': ('CHURCHW', 'ROOFR1', 'gable', None),
    'zs': ('ZSWALL', 'ROOFR2', 'flat', 3.4),
    'ou': ('OUWALL', 'ROOFFL', 'flat', 3.1),
    'ou_wing': ('KDWALL', 'ROOFR1', 'hip', 3.1),
    'ms': ('MSWALL', 'ROOFGR', 'hip', 3.0),
    'mlyn': ('MILLW', 'ROOFDK', 'hip', 3.2),
    'chalupa': ('CHALUPA', 'ROOFBR', 'gable', 3.0),
}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# --- data a terén ------------------------------------------------------------------
M = json.load(open(os.path.join(DATA, 'map.json')))
TW, TH = M['terrain']['w'], M['terrain']['h']
MW, MH = M['size']
HEI = np.fromfile(os.path.join(DATA, 'heights.bin'), dtype='<u2').reshape(TH, TW).astype(np.float64) * M['terrain']['scale']


def to_local(p):
    """herní [x, z] (sumice-hra) -> lokální metry Doomu (X na východ, Y na sever)."""
    return (p[0] - CX, -(p[1] - CZ))


def terrain_h(X, Y):
    """výška terénu (m nad terrain.min) v lokálních souřadnicích, bilineárně; X, Y mohou být pole."""
    x = np.asarray(X) + CX
    z = CZ - np.asarray(Y)
    fi = (x + MW / 2) / MW * (TW - 1)
    fj = (z + MH / 2) / MH * (TH - 1)
    fi = np.clip(fi, 0, TW - 1.001)
    fj = np.clip(fj, 0, TH - 1.001)
    i0 = np.floor(fi).astype(int)
    j0 = np.floor(fj).astype(int)
    tx, ty = fi - i0, fj - j0
    h00 = HEI[j0, i0]; h10 = HEI[j0, i0 + 1]; h01 = HEI[j0 + 1, i0]; h11 = HEI[j0 + 1, i0 + 1]
    return (h00 * (1 - tx) + h10 * tx) * (1 - ty) + (h01 * (1 - tx) + h11 * tx) * ty


Z0 = float(terrain_h(0.0, 0.0))   # výška počátku = 0 v Doomu


def clean(g):
    if g is None or g.is_empty:
        return None
    g = shapely.make_valid(g)
    g = shapely.set_precision(g, PREC)
    polys = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 0.02]
    if not polys:
        # make_valid může vrátit GeometryCollection
        polys = []
        for p in getattr(g, 'geoms', [g]):
            if p.geom_type == 'MultiPolygon':
                polys += [q for q in p.geoms if q.area > 0.02]
        if not polys:
            return None
    return MultiPolygon(polys) if len(polys) > 1 else polys[0]


# --- domy a střechy ----------------------------------------------------------------
def obb(poly):
    """orientovaný obdélník: střed C, jednotkový směr delší osy u, normála n, poloviční délky L >= W."""
    r = poly.minimum_rotated_rectangle
    pts = np.array(r.exterior.coords)[:4]
    e1 = pts[1] - pts[0]
    e2 = pts[2] - pts[1]
    l1, l2 = np.linalg.norm(e1), np.linalg.norm(e2)
    if l1 >= l2:
        u = e1 / l1; L, W = l1 / 2, l2 / 2
    else:
        u = e2 / l2; L, W = l2 / 2, l1 / 2
    C = pts.mean(axis=0)
    n = np.array([-u[1], u[0]])
    return C, u, n, L, W


def local_poly(C, u, n, pts):
    return Polygon([tuple(C + a * u + b * n) for a, b in pts])


def plane_from(C, u, n, base, du, dv, c0):
    """výška h = base + du*(P-C)·u + dv*(P-C)·n + c0  ->  (A, B, Cc): h = A*X + B*Y + Cc"""
    A = du * u[0] + dv * n[0]
    B = du * u[1] + dv * n[1]
    Cc = base + c0 - du * (C @ u) - dv * (C @ n)
    return (A, B, Cc)


def roof_faces(poly, kind, eave, pitch_deg, obbx=None):
    """rozdělí půdorys na plochy střechy; vrátí [(polygon, (A,B,C), směr_řad_ve_stupních)]."""
    C, u, n, L, W = obbx or obb(poly)
    ang = math.degrees(math.atan2(u[1], u[0]))
    if kind == 'flat' or W < 1.5:
        return [(poly, (0.0, 0.0, eave), ang)]
    t = math.tan(math.radians(pitch_deg))
    E = 3.0  # přesah oblastí, aby pokryly celý půdorys
    out = []
    if kind == 'gable' or L - W < 0.5 and kind != 'hip':
        # h = eave + t*(W - |v|)
        for s in (1, -1):
            reg = local_poly(C, u, n, [(-L - E, 0), (L + E, 0), (L + E, s * (W + E)), (-L - E, s * (W + E))])
            pl = plane_from(C, u, n, eave, 0.0, -s * t, t * W)
            out.append((reg, pl, ang))
    else:  # hip (valbová)
        r = max(0.0, L - W)
        for s in (1, -1):
            reg = local_poly(C, u, n, [(-L - E, s * (W + E)), (L + E, s * (W + E)), (r, 0), (-r, 0)])
            out.append((reg, plane_from(C, u, n, eave, 0.0, -s * t, t * W), ang))
            reg = local_poly(C, u, n, [(s * (L + E), -W - E), (s * (L + E), W + E), (s * r, 0)])
            out.append((reg, plane_from(C, u, n, eave, -s * t, 0.0, t * L), ang + 90))
    res = []
    for reg, pl, a in out:
        g = clean(poly.intersection(reg))
        if g is not None:
            res.append((g, pl, a))
    return res


def pyramid_faces(sq_center, u, n, hw, base, top):
    C = np.array(sq_center)
    t = (top - base) / hw
    out = []
    for (du, dv) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if du:
            reg = local_poly(C, u, n, [(du * hw, -hw), (du * hw, hw), (0, 0)])
            pl = plane_from(C, u, n, base, -du * t, 0.0, t * hw)
        else:
            reg = local_poly(C, u, n, [(-hw, dv * hw), (hw, dv * hw), (0, 0)])
            pl = plane_from(C, u, n, base, 0.0, -dv * t, t * hw)
        out.append((clean(reg), pl, 0.0))
    return out


def tower_end(ring_local, C, u, L):
    plus = minus = 0
    for p in ring_local:
        a = (np.array(p) - C) @ u
        if a > L * 0.45: plus += 1
        elif a < -L * 0.45: minus += 1
    if plus != minus:
        return -1 if plus > minus else 1
    return 1 if (C + u * L)[0] < (C - u * L)[0] else -1


def make_buildings(outer_poly):
    rng = random.Random(7)
    items = []   # (polygon, meta)
    towers = []
    for bi, b in enumerate(M['buildings']):
        ring = [to_local(p) for p in b['p']]
        if len(ring) < 3:
            continue
        poly = Polygon(ring)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty or not poly.within(outer_poly):
            continue
        poly = poly.simplify(0.2)
        area = poly.area
        if area < 4:
            continue
        t, st = b['t'], b.get('st')
        r = random.Random(bi * 7919 + 13)
        ground = b['y'] + b.get('dy', 0)
        lv = b.get('l')
        farm = t in ('barn', 'farm_auxiliary', 'warehouse', 'industrial') or (area > 400 and t in ('yes',) and not st)
        small = t in ('garage', 'garages', 'shed', 'roof') or (area < 25 and not st)
        C, u, n, L, W = obb(poly)
        fill = area / max(1e-6, 4 * L * W)
        if st in LANDMARK:
            wall, roof, kind, fh = LANDMARK[st]
            if st == 'church':
                wallH = 10.0
            else:
                wallH = (lv or 2) * fh
            pitch = 42 if st != 'ms' else 30
            if st == 'mlyn':
                pitch = 28
        elif t == 'chapel':
            wall, roof, kind, wallH, pitch = 'CHURCHW', 'ROOFR1', 'gable', 5.0, 45
        else:
            if not lv:
                if t in ('civic', 'school', 'retail', 'transportation'):
                    lv = 2
                elif area > 90 and r.random() < 0.35:
                    lv = 2
                else:
                    lv = 1
            if farm:
                wall = 'FARMW'
                wallH = 4.0 * lv
                roof = 'ROOFMT'
                kind = 'gable' if fill > 0.8 else 'flat'
                pitch = 14
            elif small:
                wall = 'GARAGEW'
                wallH = 3.0
                roof = 'ROOFFL'
                kind = 'flat'
                pitch = 0
            else:
                wall = HOUSE_WALLS[r.randrange(len(HOUSE_WALLS))]
                wallH = lv * 3.0
                roof = ROOF_RED[r.randrange(3)] if r.random() < 0.75 else ROOF_OTHER[r.randrange(2)]
                pitch = r.uniform(34, 43)
                if fill > 0.82:
                    kind = ('hip' if r.random() < 0.7 else 'gable') if L / max(W, 0.1) < 1.5 else 'gable'
                else:
                    kind = 'flat'
                    roof = 'ROOFFL'
            if b.get('h'):
                wallH = max(3.0, round(float(b['h']) * (0.7 if kind != 'flat' else 1.0) / 3.0) * 3.0)
        eave = ground + wallH
        faces = roof_faces(poly, kind, eave, pitch, (C, u, n, L, W))
        meta = dict(bid=bi, wall=wall, roof=roof, ground=ground, eave=eave, name=b.get('n'), st=st)
        if t == 'church' or st == 'church' or t == 'chapel':
            chapel = t == 'chapel'
            sgn = tower_end(ring, C, u, L)
            tw = min(1.4, W * 0.6) if chapel else min(3.0, W * 0.8)
            off = (L - tw) if chapel else (L + tw * 0.35)
            tc = C + u * off * sgn
            if chapel:
                th = eave + W * 0.8 + 2.5
            else:
                # textura věže má 23 m: spodek (vchod) musí sedět na nejvyšším terénu pod věží
                cs = [tuple(tc + a * u * tw + b * n * tw) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (0, 0))]
                tg = float(max(terrain_h(x, y) for x, y in cs))
                th = max(tg, ground) + 23.0
            r1 = th + (2.5 if chapel else 5.0)
            sq = local_poly(tc, u, n, [(-tw, -tw), (tw, -tw), (tw, tw), (-tw, tw)])
            towers.append((sq, tc, u, n, tw, th, r1, bi, chapel))
        items.append((poly, faces, meta))
    return items, towers


# --- liniové prvky ------------------------------------------------------------------
def buffer_line(pts, w, cap='flat'):
    if len(pts) < 2:
        return None
    ls = LineString(pts)
    return ls.buffer(w / 2, cap_style=cap, join_style='round', quad_segs=3).simplify(0.15)


def fit_plane(pts, hs):
    """rovina mostovky: sklon jen podél osy mostu, napříč vodorovně"""
    P = np.array(pts, dtype=np.float64)
    d = P[-1] - P[0]
    ln = np.linalg.norm(d)
    if ln < 1e-6:
        return (0.0, 0.0, float(np.mean(hs)))
    d /= ln
    s_ = P @ d
    a, c = np.polyfit(s_, np.array(hs, dtype=np.float64), 1)
    return (a * d[0], a * d[1], c)


def free_spot(p, roof_union, tree_pts, r=1.2):
    """místo na terénu: ne v domě, ne těsně u stromu"""
    pt = Point(p)
    if roof_union.distance(pt) < r:
        return False
    return not any(math.hypot(p[0] - t[0], p[1] - t[1]) < r + 0.8 for t in tree_pts)


def place_gameplay(start, roof_union, FL):
    """zbraň, náboje a lékárničky u kostela + monstra (Freedoom) po ulicích"""
    out = []
    tree_pts = [to_local(t[:2]) for t in M['trees']]
    near_tree = [t for t in tree_pts if math.hypot(t[0] - start[0], t[1] - start[1]) < 80]

    def item(kind, p, angle=0, flags=FL):
        out.append(dict(type=kind, x=round(p[0] * U, 1), y=round(p[1] * U, 1), angle=angle, **flags))

    # u věže kostela: brokovnice, krabice nábojů, lékárnička
    sx, sy = start
    for kind, (dx, dy) in ((2001, (9, 0)), (2049, (9, -3)), (2011, (9, 3)), (2008, (12, -5))):
        p = (sx + dx, sy + dy)
        for k in range(12):
            if free_spot(p, roof_union, near_tree):
                break
            p = (p[0] - 1.0, p[1] + (0.7 if k % 2 else -0.7))
        item(kind, p)

    # kandidáti: body na ulicích a chodnících
    cand = []
    for r in M['roads']:
        if r['t'] not in ('secondary', 'residential', 'service', 'unclassified', 'footway', 'track'):
            continue
        for q in r['p'][::6]:
            p = to_local(q)
            if not (PLAY[0] + 20 < p[0] < PLAY[2] - 20 and PLAY[1] + 20 < p[1] < PLAY[3] - 20):
                continue
            d = math.hypot(p[0] - sx, p[1] - sy)
            if 55 < d < 520:
                cand.append((p, d))
    rnd = random.Random(1993)
    rnd.shuffle(cand)
    tree_set = [t for t in tree_pts if PLAY[0] < t[0] < PLAY[2] and PLAY[1] < t[1] < PLAY[3]]
    from shapely import STRtree
    ttree = STRtree([Point(t) for t in tree_set])
    chosen = []
    for p, d in cand:
        if any(math.hypot(p[0] - c[0], p[1] - c[1]) < 22 for c, _ in chosen):
            continue
        if roof_union.distance(Point(p)) < 1.5 or len(ttree.query(Point(p), predicate='dwithin', distance=2.0)):
            continue
        chosen.append((p, d))
        if len(chosen) >= 46:
            break
    # monstra: blíž ke kostelu slabší, dál silnější
    nmon = 0
    for i, (p, d) in enumerate(chosen):
        if i < 34:
            if d < 150:
                kind = rnd.choice([3004, 3004, 3004, 9])            # zombík, brokovník
            elif d < 300:
                kind = rnd.choice([3004, 9, 9, 3001])               # + imp
            else:
                kind = rnd.choice([9, 3001, 3001, 3002])            # + démon
            # na lehké obtížnosti jen každé druhé
            fl = dict(FL)
            if i % 2:
                fl.update(skill1=False, skill2=False)
            ang = int(math.degrees(math.atan2(sy - p[1], sx - p[0]))) % 360
            item(kind, p, ang, fl)
            nmon += 1
        else:
            # náboje a zdraví po vsi
            item(rnd.choice([2007, 2008, 2008, 2049, 2011, 2012]), p)
    log('monster:', nmon, 'předmětů:', len(out) - nmon)
    return out


def main():
    outer = sbox(*OUTER)
    layers = []   # (geom, meta) v pořadí priority (první vyhrává)

    # domy (+ věže kostelů nad lodí)
    bitems, towers = make_buildings(outer)
    for sq, tc, u, n, tw, th, r1, bi, chapel in towers:
        meta = dict(bid=bi, wall='CHTOWER' if not chapel else 'CHURCHW', roof='ROOFDK', ground=None, eave=th, st='tower')
        for g, pl, a in pyramid_faces(tc, u, n, tw, th, r1):
            layers.append((g, dict(kind='roof', plane=pl, flat='ROOFDK', rot=a, **meta)))
    for poly, faces, meta in bitems:
        for g, pl, a in faces:
            layers.append((g, dict(kind='roof', plane=pl, flat=meta['roof'], rot=a, **meta)))
    log('domy:', len(bitems), 'věže:', len(towers))

    # mosty (silnice s b=1)
    for r in M['roads']:
        if r.get('b') and r.get('h') and r['s'] or (r.get('b') and r.get('h')):
            pts = [to_local(p) for p in r['p']]
            g = clean(buffer_line(pts, r['w'] + 0.6))
            if g is None or not g.intersects(outer):
                continue
            pl = fit_plane(pts, r['h'])
            layers.append((g, dict(kind='bridge', plane=pl, flat='ASPHALT' if r['s'] else 'WOODFL', wall='CONCWAL')))
    for r in M['rails']:
        if r.get('b'):
            pts = [to_local(p) for p in r['p']]
            g = clean(buffer_line(pts, 4.0))
            if g is None or not g.intersects(outer):
                continue
            layers.append((g, dict(kind='bridge', plane=fit_plane(pts, r['h']), flat='BALLAST', wall='CONCWAL')))

    def terr(geom, flat):
        if geom is not None and geom.intersects(outer):
            layers.append((geom, dict(kind='terrain', flat=flat)))

    # voda
    for w in M['water']:
        if w.get('u'):
            continue
        terr(clean(buffer_line([to_local(p) for p in w['p']], max(w['w'], 3.0), cap='round')), 'WATER')
    for p in M['ponds']:
        terr(clean(Polygon([to_local(q) for q in p['p']])), 'POND')
    # koleje
    for r in M['rails']:
        terr(clean(buffer_line([to_local(p) for p in r['p']], 3.6)), 'BALLAST')
    # silnice: asfalt > chodníky > polní cesty
    asph, foot, track = [], [], []
    for r in M['roads']:
        g = buffer_line([to_local(p) for p in r['p']], r['w'], cap='round')
        if g is None:
            continue
        if r['t'] in ('footway', 'steps', 'pedestrian') and r['s']:
            foot.append(g)
        elif r['t'] in ('path', 'cycleway') and r['s']:
            (asph if r['t'] == 'cycleway' else foot).append(g)
        elif r['s']:
            asph.append(g)
        else:
            track.append(g)
    terr(clean(unary_union(asph).simplify(0.2)), 'ASPHALT')
    terr(clean(unary_union(foot).simplify(0.2)), 'PAVING')
    terr(clean(unary_union(track).simplify(0.2)), 'DIRT')
    # plochy
    prio = ['pitch', 'playground', 'pumptrack', 'parking', 'cemetery', 'water', 'farmyard', 'forest',
            'scrub', 'orchard', 'meadow', 'grass', 'farmland', 'residential']
    areas = sorted(M['areas'], key=lambda a: prio.index(a['c']) if a['c'] in prio else 99)
    for a in areas:
        polys = []
        for i, ring in enumerate(a['p']):
            if len(ring) < 3:
                continue
            polys.append(Polygon([to_local(p) for p in ring]))
        g = unary_union([p.buffer(0) for p in polys])
        for hole in a.get('holes', []):
            if len(hole) >= 3:
                g = g.difference(Polygon([to_local(p) for p in hole]).buffer(0))
        g = clean(g.simplify(0.4))
        flat = AREA_FLAT.get(a['c'], 'GRASS1')
        if a['c'] == 'farmland':
            flat = FIELD_FLATS[a.get('id', 0) % 4]
        if a['c'] == 'pitch' and a.get('su') == 'clay':
            flat = 'CLAY'
        if a['c'] == 'water':
            flat = 'POND'
        terr(g, flat)
    # základ: zahrady a tráva
    layers.append((outer, dict(kind='terrain', flat='GRASS1')))

    # --- vyřezání: každé místo patří první vrstvě, která ho pokrývá -----------------
    log('vrstev:', len(layers))
    carved = []
    covered = None
    for g, meta in layers:
        g = g.intersection(outer)
        if covered is not None:
            g = g.difference(covered)
        g = clean(g)
        if g is None:
            continue
        covered = g if covered is None else shapely.set_precision(unary_union([covered, g]), PREC)
        carved.append((g, meta))
    log('vyřezáno:', len(carved))

    # --- rovinná síť a triangulace --------------------------------------------------
    lines = [g.boundary for g, _ in carved]
    lines.append(sbox(*PLAY).boundary)
    noded = shapely.set_precision(unary_union(lines), PREC)
    noded = unary_union(noded)  # znovu uzly po zaokrouhlení
    segs = []
    for ls in getattr(noded, 'geoms', [noded]):
        c = list(ls.coords)
        for a, b in zip(c, c[1:]):
            if a != b:
                segs.append((a, b))
    vid = {}
    V = []

    def vi(p):
        k = (round(p[0], 3), round(p[1], 3))
        if k not in vid:
            vid[k] = len(V)
            V.append(k)
        return vid[k]
    S = set()
    for a, b in segs:
        ia, ib = vi(a), vi(b)
        if ia != ib:
            S.add((min(ia, ib), max(ia, ib)))
    log('vrcholů hranic:', len(V), 'úseček:', len(S))

    # pomocné body terénu (mřížka), ne do domů a ne těsně k hranám
    roof_union = unary_union([g for g, m in carved if m['kind'] != 'terrain'])
    seg_tree = shapely.STRtree([LineString([V[a], V[b]]) for a, b in S])
    pts = []
    for (x0, y0, x1, y1), s in ((VILLAGE, STEINER_IN), (OUTER, STEINER_OUT)):
        xs = np.arange(x0 + s / 2, x1, s)
        ys = np.arange(y0 + s / 2, y1, s)
        gx, gy = np.meshgrid(xs, ys)
        cand = np.c_[gx.ravel(), gy.ravel()]
        if s == STEINER_OUT:
            vx0, vy0, vx1, vy1 = VILLAGE
            keep = ~((cand[:, 0] > vx0) & (cand[:, 0] < vx1) & (cand[:, 1] > vy0) & (cand[:, 1] < vy1))
            cand = cand[keep]
        pts.append(cand)
    cand = np.vstack(pts)
    cp = shapely.points(cand)
    near = seg_tree.query(cp, predicate='dwithin', distance=2.5)
    bad = np.zeros(len(cand), bool)
    bad[near[0]] = True
    bad |= shapely.contains(roof_union, cp) if roof_union is not None else False
    for p in cand[~bad]:
        vi((round(float(p[0]), 2), round(float(p[1]), 2)))
    log('pomocných bodů:', int((~bad).sum()))

    Va = np.array(V, dtype=np.float64)
    Sa = np.array(sorted(S), dtype=np.int32)
    T = tr.triangulate({'vertices': Va, 'segments': Sa}, 'p')
    TV = T['vertices']
    TT = T['triangles']
    log('trojúhelníků:', len(TT), 'vrcholů:', len(TV), '(navíc od triangle:', len(TV) - len(Va), ')')

    # --- klasifikace trojúhelníků ----------------------------------------------------
    cent = TV[TT].mean(axis=1)
    ctree = shapely.STRtree([g for g, _ in carved])
    hits = ctree.query(shapely.points(cent), predicate='within')
    owner = np.full(len(TT), -1)
    # první vrstva vyhrává (carved jsou disjunktní, ale pro jistotu)
    order = np.lexsort((hits[1], hits[0]))
    for ti, ci in zip(hits[0][order][::-1], hits[1][order][::-1]):
        owner[ti] = ci
    miss = owner < 0
    if miss.any():
        log('trojúhelníků bez vrstvy:', int(miss.sum()), '-> tráva')

    # --- sektory ---------------------------------------------------------------------
    sectors = []      # dict(plane=(A,B,C) v m, flat, light, rot, meta)
    tri_sector = np.zeros(len(TT), int)
    region_sector = {}
    sun = np.array([-0.45, 0.35, 0.82]); sun /= np.linalg.norm(sun)
    TH_ = terrain_h(TV[:, 0], TV[:, 1])
    for ti, tri in enumerate(TT):
        ci = owner[ti]
        meta = carved[ci][1] if ci >= 0 else dict(kind='terrain', flat='GRASS1')
        if meta['kind'] == 'terrain':
            P = TV[tri]
            h = TH_[tri]
            # rovina přes tři body
            A_ = np.c_[P, np.ones(3)]
            try:
                pl = tuple(np.linalg.solve(A_, h))
            except np.linalg.LinAlgError:
                pl = (0.0, 0.0, float(h.mean()))
            nrm = np.array([-pl[0], -pl[1], 1.0]); nrm /= np.linalg.norm(nrm)
            shade = float(nrm @ sun)
            # doomovské světlo: po skocích 8, svahy od slunce tmavší
            light = int(np.clip(200 + 120 * (shade - 0.84), 176, 224)) // 8 * 8
            if meta['flat'] in ('WATER', 'POND'):
                light = 200
            sectors.append(dict(plane=pl, flat=meta['flat'], light=light, rot=0.0, kind='terrain', cpt=tuple(P.mean(axis=0))))
            tri_sector[ti] = len(sectors) - 1
        else:
            if ci not in region_sector:
                pl = meta['plane']
                nrm = np.array([-pl[0], -pl[1], 1.0]); nrm /= np.linalg.norm(nrm)
                shade = float(nrm @ sun)
                light = int(np.clip(192 + 100 * (shade - 0.75), 160, 232)) // 8 * 8
                sectors.append(dict(plane=pl, flat=meta['flat'], light=light, rot=meta.get('rot', 0.0),
                                    kind=meta['kind'], wall=meta.get('wall'), bid=meta.get('bid'),
                                    cpt=tuple(TV[TT[ti]].mean(axis=0))))
                region_sector[ci] = len(sectors) - 1
            tri_sector[ti] = region_sector[ci]
    log('sektorů:', len(sectors))

    # --- hrany -> linedefy -----------------------------------------------------------
    edges = {}   # (min,max) -> {left-of(a->b) sector, ...}
    for ti, (a, b, c) in enumerate(TT):
        # triangle vrací trojúhelníky proti směru hodinek (osa Y nahoru = sever): vnitřek je vlevo
        P = TV[[a, b, c]]
        cross = (P[1, 0] - P[0, 0]) * (P[2, 1] - P[0, 1]) - (P[1, 1] - P[0, 1]) * (P[2, 0] - P[0, 0])
        if cross < 0:
            b, c = c, b
        s = tri_sector[ti]
        for u_, v_ in ((a, b), (b, c), (c, a)):
            key = (min(u_, v_), max(u_, v_))
            e = edges.setdefault(key, [None, None])  # [sektor vlevo od min->max, sektor vlevo od max->min]
            if u_ < v_:
                e[0] = s
            else:
                e[1] = s

    play = PLAY

    def on_play_border(p, q):
        for k, v in ((0, play[0]), (0, play[2])):
            if abs(p[0] - v) < 0.01 and abs(q[0] - v) < 0.01:
                return True
        for k, v in ((1, play[1]), (1, play[3])):
            if abs(p[1] - v) < 0.01 and abs(q[1] - v) < 0.01:
                return True
        return False

    def plane_h(sec, p):
        A, B, C = sec['plane']
        return A * p[0] + B * p[1] + C

    used_v = {}
    out_v = []

    def ov(i):
        if i not in used_v:
            used_v[i] = len(out_v)
            out_v.append(TV[i])
        return used_v[i]

    linedefs = []
    sidedefs = []
    for (i, j), (sl, sr) in edges.items():
        if sl is not None and sl == sr:
            continue   # vnitřní hrana jednoho sektoru (střecha)
        p, q = TV[i], TV[j]
        # Doom: přední strana je VPRAVO od v1->v2. Sektor sl je vlevo od i->j, tedy vpravo od j->i.
        if sl is not None:
            v1, v2, front, back = j, i, sl, sr
        else:
            v1, v2, front, back = i, j, sr, None
        P1, P2 = TV[v1], TV[v2]
        d = P2 - P1
        ln = float(np.hypot(*d))
        if ln < 1e-6:
            continue
        dirv = d / ln
        offx = float((P1 @ dirv) * U) % 128.0
        # orientace stěny pro stínování (normála přední strany = vpravo)
        nrm = np.array([dirv[1], -dirv[0]])

        def side(sec_i, other_i, facing):
            sd = dict(sector=sec_i, offsetx=int(round(offx)) % 128)
            if other_i is not None:
                me, ot = sectors[sec_i], sectors[other_i]
                hi = max(plane_h(ot, P1) - plane_h(me, P1), plane_h(ot, P2) - plane_h(me, P2))
                if hi > 0.05 and ot.get('wall'):
                    sd['texturebottom'] = ot['wall']
                    lit = int(round(-28 * float(facing @ np.array([0.55, -0.83]))))
                    sd['light'] = lit
            sidedefs.append(sd)
            return len(sidedefs) - 1
        ld = dict(v1=ov(v1), v2=ov(v2))
        ld['sidefront'] = side(front, back, nrm)
        if back is not None:
            ld['sideback'] = side(back, front, -nrm)
            ld['twosided'] = True
            if on_play_border(P1, P2):
                ld['blocking'] = True
        else:
            # vnější okraj mapy: horizont
            sidedefs[ld['sidefront']]['texturemiddle'] = 'HORIZON'
            ld['special'] = 9   # Line_Horizon
            ld['blocking'] = True
        linedefs.append(ld)
    log('linedefů:', len(linedefs), 'sidedefů:', len(sidedefs), 'vrcholů:', len(out_v))

    # --- věci: hráč a stromy ---------------------------------------------------------
    things = []
    start = (-38.0, 3.0)
    for st in [(-38.0, 3.0), (-30.0, -8.0), (-45.0, 15.0)]:
        if not roof_union.contains(Point(st)):
            start = st
            break
    FL = dict(skill1=True, skill2=True, skill3=True, skill4=True, skill5=True, single=True, coop=True, dm=True)
    things.append(dict(type=1, x=start[0] * U, y=start[1] * U, angle=0, **FL))
    things.append(dict(type=11, x=start[0] * U, y=start[1] * U, angle=0, **FL))
    tree_types = {0: 20000, 1: 20001, 2: 20002, 3: 20003, 4: 20004}
    tp = []
    for t in M['trees']:
        X, Y = to_local(t[:2])
        if not (OUTER[0] + 5 < X < OUTER[2] - 5 and OUTER[1] + 5 < Y < OUTER[3] - 5):
            continue
        tp.append((X, Y, int(t[2]), float(t[3])))
    tpts = shapely.points(np.array([(a, b) for a, b, _, _ in tp]))
    inside = shapely.contains(roof_union, tpts)
    rnd = random.Random(3)
    ntrees = 0
    for (X, Y, k, sc), bad in zip(tp, inside):
        if bad:
            continue
        things.append(dict(type=tree_types.get(k, 20000), x=round(X * U, 1), y=round(Y * U, 1),
                           angle=rnd.randrange(0, 360, 45), scale=round(max(0.55, min(1.6, sc)), 2), **FL))
        ntrees += 1
    log('stromů:', ntrees)
    things += place_gameplay(start, roof_union, FL)

    # --- zápis TEXTMAP ---------------------------------------------------------------
    def fmt(v):
        if isinstance(v, bool):
            return 'true' if v else 'false'
        if isinstance(v, str):
            return '"' + v.replace('"', '') + '"'
        if isinstance(v, float):
            return ('%.4f' % v).rstrip('0').rstrip('.') if abs(v) < 1e6 else '%.1f' % v
        return str(v)

    out = ['namespace = "zdoom";']
    for t in things:
        out.append('thing { ' + ' '.join(f'{k} = {fmt(v)};' for k, v in t.items()) + ' }')
    for x, y in out_v:
        out.append(f'vertex {{ x = {x * U:.3f}; y = {y * U:.3f}; }}')
    for ld in linedefs:
        out.append('linedef { ' + ' '.join(f'{k} = {fmt(v)};' for k, v in ld.items()) + ' }')
    for sd in sidedefs:
        out.append('sidedef { ' + ' '.join(f'{k} = {fmt(v)};' for k, v in sd.items()) + ' }')
    for s in sectors:
        A, B, C = s['plane']
        # výška v jednotkách Doomu: z = A*X + B*Y + (C - Z0)*U, kde X, Y jsou v jednotkách
        a, b, c, d = -A, -B, 1.0, -(C - Z0) * U
        nl = math.sqrt(a * a + b * b + c * c)
        a, b, c, d = a / nl, b / nl, c / nl, d / nl
        hf = int(round((A * s['cpt'][0] + B * s['cpt'][1] + C - Z0) * U))
        f = dict(texturefloor=s['flat'], textureceiling='F_SKY1', heightfloor=hf, heightceiling=SKY_H,
                 lightlevel=s['light'])
        if abs(A) > 1e-7 or abs(B) > 1e-7:
            f.update(floorplane_a=a, floorplane_b=b, floorplane_c=c, floorplane_d=d)
        if s.get('rot'):
            f['rotationfloor'] = round(-s['rot'] % 360, 2)
        out.append('sector { ' + ' '.join(f'{k} = {fmt(v)};' for k, v in f.items()) + ' }')
    os.makedirs(os.path.join(ROOT, 'build'), exist_ok=True)
    path = os.path.join(ROOT, 'build', 'TEXTMAP')
    with open(path, 'w') as fh:
        fh.write('\n'.join(out) + '\n')
    log('zapsáno', path, os.path.getsize(path) // 1024, 'kB')


if __name__ == '__main__':
    main()
