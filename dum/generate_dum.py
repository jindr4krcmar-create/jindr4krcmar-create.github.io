#!/usr/bin/env python3
"""Generátor výkresové dokumentace: rodinný dům, 2 NP, bez podsklepení.
Výstup: dum_rodinny.dxf (model 1:1 v mm + list A1 s viewporty v měřítku 1:50).
Spuštění: python3 generate_dum.py"""
import math
import os
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union, nearest_points, substring

from cadlib import *

OUT = os.path.dirname(os.path.abspath(__file__))
E, N, P = 0.40, 0.25, 0.15            # tloušťky zdí: obvodová, nosná vnitřní, příčka
D = 0.045                              # poloviční rozteč přívod/zpátečka
FLOOR_H = 3.0                          # výška podlaží (podlaha-podlaha)
RISERS = 18                            # počet stupňů mezi podlažími
RISE, TREAD = FLOOR_H / RISERS, 0.28

# ---------------------------------------------------------------- stěny (osy, m)
WALLS_1 = [
    ("H", 0.2, 0.2, 10.8, E), ("H", 9.8, 0.2, 10.8, E),
    ("V", 0.2, 0.2, 9.8, E), ("V", 10.8, 0.2, 9.8, E),
    ("H", 4.8, 0.2, 10.8, N),
    ("V", 3.8, 0.2, 4.8, P), ("V", 7.4, 0.2, 4.8, N),
    ("H", 2.6, 7.4, 10.8, P),
    ("V", 5.4, 4.8, 9.8, N),
]
WALLS_2 = WALLS_1 + [("V", 7.4, 4.8, 9.8, P)]

# ---------------------------------------------------------------- otvory
# (druh, osa, souřadnice zdi, střed, šířka, tloušťka, [pant, strana])
OPEN_1 = [
    ("win", "H", 0.2, 2.0, 1.4, E), ("win", "H", 0.2, 8.9, 1.0, E),
    ("win", "V", 0.2, 7.0, 1.4, E),
    ("win", "H", 9.8, 2.0, 1.8, E), ("win", "H", 9.8, 7.6, 2.0, E), ("win", "H", 9.8, 9.5, 1.4, E),
    ("win", "V", 10.8, 6.3, 1.2, E),
    ("pdoor", "H", 9.8, 4.0, 1.2, E),
    ("door", "H", 0.2, 4.8, 1.0, E, "hi", +1),
    ("door", "V", 3.8, 0.95, 0.9, P, "lo", -1),
    ("door", "V", 7.4, 1.2, 0.8, N, "hi", +1),
    ("door", "V", 7.4, 3.7, 0.8, N, "lo", -1),
    ("door", "H", 4.8, 6.7, 0.9, N, "lo", +1),
    ("open", "V", 5.4, 7.0, 2.2, N),
]
OPEN_2 = [
    ("win", "H", 0.2, 2.0, 1.4, E), ("win", "H", 0.2, 4.8, 1.0, E), ("win", "H", 0.2, 8.9, 1.0, E),
    ("win", "V", 0.2, 3.0, 1.2, E), ("win", "V", 0.2, 7.0, 1.4, E),
    ("win", "H", 9.8, 1.9, 1.8, E), ("win", "H", 9.8, 3.7, 1.4, E),
    ("win", "H", 9.8, 6.4, 1.0, E), ("win", "H", 9.8, 9.2, 1.4, E),
    ("win", "V", 10.8, 6.9, 1.4, E),
    ("door", "V", 3.8, 0.95, 0.9, P, "lo", -1),
    ("door", "V", 7.4, 1.2, 0.8, N, "hi", +1),
    ("door", "V", 7.4, 3.7, 0.8, N, "lo", +1),
    ("door", "V", 7.4, 5.9, 0.8, P, "lo", +1),
    ("door", "V", 5.4, 5.9, 0.9, N, "lo", -1),
    ("open", "H", 4.8, 6.7, 0.9, N),
]

# ---------------------------------------------------------------- místnosti
# id, název, (x0,x1,y0,y1) osy, tloušťky (z,v,j,s), podlaha, poloha popisku
ROOMS_1 = [
    ("1.01", "Hala se schodištěm", (3.8, 7.4, 0.2, 4.8), (P, N, E, N), "keramická dlažba", (6.65, 2.3)),
    ("1.02", "Ložnice 4 (host / pracovna)", (0.2, 3.8, 0.2, 4.8), (E, P, E, N), "laminátová plovoucí", (2.1, 1.85)),
    ("1.03", "Koupelna 1 s WC", (7.4, 10.8, 0.2, 2.6), (N, E, E, P), "keramická dlažba", (9.45, 1.2)),
    ("1.04", "Technická místnost (kotel)", (7.4, 10.8, 2.6, 4.8), (N, E, P, N), "keramická dlažba", (8.45, 3.85)),
    ("1.05", "Obývací pokoj", (0.2, 5.4, 4.8, 9.8), (E, N, N, E), "dřevěná podlaha", (3.95, 6.45)),
    ("1.06", "Kuchyň s jídelnou", (5.4, 10.8, 4.8, 9.8), (N, E, N, E), "keramická dlažba", (9.0, 8.5)),
]
ROOMS_2 = [
    ("2.01", "Chodba a schodiště", (3.8, 7.4, 0.2, 4.8), (P, N, E, N), "dřevěná podlaha", (6.65, 2.3)),
    ("2.02", "Dětský pokoj 1", (0.2, 3.8, 0.2, 4.8), (E, P, E, N), "dřevěná podlaha", (2.0, 2.1)),
    ("2.03", "Koupelna 2 s WC", (7.4, 10.8, 0.2, 2.6), (N, E, E, P), "keramická dlažba", (9.45, 1.2)),
    ("2.04", "Šatna", (7.4, 10.8, 2.6, 4.8), (N, E, P, N), "dřevěná podlaha", (9.1, 3.7)),
    ("2.05", "Dětský pokoj 2", (7.4, 10.8, 4.8, 9.8), (P, E, N, E), "dřevěná podlaha", (9.1, 7.3)),
    ("2.06", "Ložnice rodičů", (0.2, 5.4, 4.8, 9.8), (E, N, N, E), "dřevěná podlaha", (2.9, 7.0)),
    ("2.07", "Chodba", (5.4, 7.4, 4.8, 9.8), (N, P, N, E), "dřevěná podlaha", (6.4, 7.5)),
]
LABEL_SHORT = {"1.01": "Hala", "1.04": "Tech. místnost", "1.02": "Ložnice 4", "2.01": "Chodba", "1.06": "Kuchyň + jídelna"}
STAIR_OPENING = (3.95, 1.435, 6.05, 4.675)   # otvor ve stropě nad schodištěm (x0,y0,x1,y1)


def fmt_area(a):
    return f"{a:.1f}".replace(".", ",") + " m²"


def room_poly(room, floor):
    x0, x1, y0, y1 = room[2]
    tw, te, ts, tn = room[3]
    pg = box(x0 + tw / 2, y0 + ts / 2, x1 - te / 2, y1 - tn / 2)
    if room[0] == "2.01":
        pg = pg.difference(box(*STAIR_OPENING))
    return pg


# ---------------------------------------------------------------- stavba půdorysu
def build_walls(sh, walls, openings):
    polys = [LineString(wp_pair(ax, c, a0, a1)).buffer(t / 2, cap_style=3) for ax, c, a0, a1, t in walls]
    u = unary_union(polys)
    cuts = []
    for o in openings:
        kind, ax, c, mid, w, t = o[:6]
        a0, a1 = mid - w / 2, mid + w / 2
        cuts.append(box(a0, c - t / 2 - 0.003, a1, c + t / 2 + 0.003) if ax == "H"
                    else box(c - t / 2 - 0.003, a0, c + t / 2 + 0.003, a1))
    u = u.difference(unary_union(cuts))
    sh.hatch_poly(u)
    sh.outline_poly(u)
    return u


def wp_pair(ax, c, a0, a1):
    return [(a0, c), (a1, c)] if ax == "H" else [(c, a0), (c, a1)]


def draw_openings(sh, openings):
    for o in openings:
        kind, ax, c, mid, w, t = o[:6]
        a0, a1 = mid - w / 2, mid + w / 2
        if kind in ("win", "pdoor"):
            for n in (-t / 2, t / 2):
                sh.line(wp(ax, c, a0, n), wp(ax, c, a1, n), "OKNA")
            for n in (-0.03, 0.03):
                sh.line(wp(ax, c, a0, n), wp(ax, c, a1, n), "OKNA", 13)
            if kind == "pdoor":                      # dvoukřídlé terasové dveře
                for hinge_a, free_a in ((a0, mid), (a1, mid)):
                    door_leaf(sh, ax, c, hinge_a, free_a, w / 2, +1)
        elif kind == "open":
            for n in (-t / 2, t / 2):
                sh.line(wp(ax, c, a0, n), wp(ax, c, a1, n), "DVERE", 13, "DASHED_MM")
        elif kind == "door":
            hinge, side = o[6], o[7]
            ha, fa = (a0, a1) if hinge == "lo" else (a1, a0)
            door_leaf(sh, ax, c, ha, fa, w, side)
            for n in (-t / 2, t / 2):
                sh.line(wp(ax, c, a0, n), wp(ax, c, a1, n), "DVERE", 13)


def door_leaf(sh, ax, c, ha, fa, w, side):
    hp = wp(ax, c, ha, 0)
    op = wp(ax, c, ha, side * w)          # otevřený list
    cp = wp(ax, c, fa, 0)                 # zavřený list
    d = 0.02 * (1 if fa > ha else -1)     # tloušťka listu
    sh.poly([wp(ax, c, ha, 0), wp(ax, c, ha, side * w), wp(ax, c, ha + d * 2, side * w), wp(ax, c, ha + d * 2, 0)],
            "DVERE", True, 18)
    a_open = math.degrees(math.atan2(op[1] - hp[1], op[0] - hp[0]))
    a_clos = math.degrees(math.atan2(cp[1] - hp[1], cp[0] - hp[0]))
    if (a_clos - a_open) % 360 < 180:
        s, e = a_open, a_clos
    else:
        s, e = a_clos, a_open
    sh.arc(hp, w, s, e, "DVERE")


def stairs(sh, upper):
    y0 = STAIR_OPENING[1]
    xa0, xa1, xb0, xb1 = 3.95, 4.95, 5.05, 6.05
    ytop = y0 + TREAD * 8
    lay_a = "SCHODY"
    for k in range(9):
        y = y0 + TREAD * k
        sh.line((xa0, y), (xa1, y), lay_a, 18, "DASHED_MM" if upper else None)
        sh.line((xb0, y), (xb1, y), lay_a, 18, None)
    sh.line((xa0, y0), (xa0, ytop + 1.0), lay_a, 25, "DASHED_MM" if upper else None)
    sh.line((xa1, y0), (xa1, ytop), lay_a, 25, "DASHED_MM" if upper else None)
    sh.line((xb0, y0), (xb0, ytop), lay_a, 25)
    sh.line((xb1, y0), (xb1, ytop + 1.0), lay_a, 25)
    sh.line((xa0, ytop + 1.0), (xb1, ytop + 1.0), lay_a, 25)
    sh.line((xa0, ytop), (xb1, ytop), lay_a, 25)
    if not upper:
        # chodicí čára + šipka nahoru
        sh.poly([(4.45, y0 + 0.2), (4.45, ytop + 0.5), (5.55, ytop + 0.5), (5.55, y0 + 0.25)], "SCHODY", False, 13)
        sh.circle((4.45, y0 + 0.2), 0.04, "SCHODY")
        sh.poly([(5.55, y0 + 0.05), (5.47, y0 + 0.28), (5.63, y0 + 0.28)], "SCHODY", True, 13)
        sh.text(f"{RISERS} x {RISE*1000:.0f}/{TREAD*1000:.0f}", 5.0, y0 + 0.62, 100, "POPIS", rot=90)
        sh.text("NAHORU", 4.45, ytop + 0.78, 100, "POPIS")
    else:
        # zábradlí kolem otvoru
        x0, yy0, x1, yy1 = STAIR_OPENING
        for off in (0.0, 0.05):
            sh.poly([(x0 - off, yy0), (x0 - off, yy1 + off), (x1 + off, yy1 + off), (x1 + off, yy0)], "SCHODY", False, 18)
        sh.poly([(5.55, ytop + 0.5), (5.55, y0 + 0.25), (4.45, y0 + 0.25)][:2], "SCHODY", False, 13)
        sh.poly([(5.55, ytop + 0.5), (5.55, y0 + 0.28)], "SCHODY", False, 13)
        sh.poly([(5.55, y0 + 0.05), (5.47, y0 + 0.28), (5.63, y0 + 0.28)], "SCHODY", True, 13)
        sh.text("SCHODIŠTĚ (otvor)", 5.0, ytop + 0.75, 90, "POPIS")


def bed(sh, x0, y0, x1, y1, head):
    sh.rect(x0, y0, x1, y1, "NABYTEK")
    pw = 0.45
    if head == "W": sh.rect(x0 + 0.03, y0 + 0.08, x0 + 0.03 + pw, y1 - 0.08, "NABYTEK")
    if head == "E": sh.rect(x1 - 0.03 - pw, y0 + 0.08, x1 - 0.03, y1 - 0.08, "NABYTEK")
    if head == "N": sh.rect(x0 + 0.08, y1 - 0.03 - pw, x1 - 0.08, y1 - 0.03, "NABYTEK")
    if head == "S": sh.rect(x0 + 0.08, y0 + 0.03, x1 - 0.08, y0 + 0.03 + pw, "NABYTEK")


def furn(sh, x0, y0, x1, y1, label=None, h=80):
    sh.rect(x0, y0, x1, y1, "NABYTEK")
    if label:
        sh.text(label, (x0 + x1) / 2, (y0 + y1) / 2, h, "NABYTEK", rot=0 if (x1 - x0) >= (y1 - y0) else 90)


def table_chairs(sh, x0, y0, x1, y1, nx=3, ny=1):
    sh.rect(x0, y0, x1, y1, "NABYTEK")
    for i in range(nx):
        cx = x0 + (x1 - x0) * (i + 0.5) / nx
        sh.rect(cx - 0.2, y0 - 0.5, cx + 0.2, y0 - 0.1, "NABYTEK")
        sh.rect(cx - 0.2, y1 + 0.1, cx + 0.2, y1 + 0.5, "NABYTEK")


# ---------------------------------------------------------------- potrubí a armatury
def seg_at(points, dist):
    ls = LineString(points)
    dist = max(0.0, min(dist, ls.length))
    p = ls.interpolate(dist)
    q = ls.interpolate(min(dist + 0.01, ls.length)) if dist < ls.length - 0.011 else p
    r = ls.interpolate(max(dist - 0.01, 0)) if dist >= ls.length - 0.011 else p
    dx, dy = (q.x - r.x, q.y - r.y) if q != r else (1, 0)
    # směr úseku
    ang = math.degrees(math.atan2(dy, dx))
    return (p.x, p.y), ang


def draw_pair(sh, points, d=D, last=None, free="end"):
    """Přívod+zpátečka. last=(stěna, líc, pozice, délka) posledního radiátoru: každá trubka
    se zkrátí a končí přesně u své přípojky (nepokračuje dál); free = volný konec trasy (end/start)."""
    ls = LineString(points)
    out = []
    for sgn, lay, which in ((+1, "TOPENI_PRIVOD", "S"), (-1, "TOPENI_ZPATECKA", "R")):
        oc = ls.offset_curve(sgn * d, join_style=2)
        geoms = [oc] if oc.geom_type == "LineString" else list(oc.geoms)
        for g in geoms:
            if last:
                wall, face, pos, length = last
                a = pos - length / 2 - 0.1 if which == "S" else pos + length / 2 + 0.1
                m = Point(wall_pt(wall, face, a, 0.05))
                if Point(g.coords[0]).distance(Point(points[0])) > Point(g.coords[-1]).distance(Point(points[0])):
                    g = LineString(list(g.coords)[::-1])        # směr jako u trasy
                g = substring(g, 0, g.project(m)) if free == "end" else substring(g, g.project(m), g.length)
                if g.length < 0.02:                              # přípojka leží před začátkem větve
                    continue
            sh.poly(list(g.coords), lay, False)
        out.append(oc)
    return out


RX, RY = 7.75, 4.35        # stoupačka S1: osa (přívod vlevo, zpátečka vpravo), horní konec v 1.NP / pata ve 2.NP


def riser_sym(sh, up, r=0.035, ln=0.20):
    """Kolečko + šipka na přívodu i zpátečce: nahoru = šipka 45° doprava nahoru, dolů = 45° doleva dolů."""
    k = 1 if up else -1
    for x, lay in ((RX - D, "TOPENI_PRIVOD"), (RX + D, "TOPENI_ZPATECKA")):
        sh.circle((x, RY), r, lay).dxf.linetype = "CONTINUOUS"
        c = math.sqrt(0.5)
        a = (x + k * r * c, RY + k * r * c)
        b = (a[0] + k * ln * c, a[1] + k * ln * c)
        sh.poly([a, b], lay, False, None, "CONTINUOUS")
        px, py = -k * c * 0.03, k * c * 0.03                    # kolmice k šipce
        h = (b[0] - k * c * 0.07, b[1] - k * c * 0.07)
        sh.poly([b, (h[0] + px, h[1] + py), (h[0] - px, h[1] - py)], lay, True, None, "CONTINUOUS")


def on_pair(points, dist, which, off=D):
    """Bod a úhel na přívodu(+) / zpátečce(-) ve vzdálenosti dist od začátku trasy."""
    (x, y), ang = seg_at(points, dist)
    nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
    s = +1 if which == "S" else -1
    return (x + s * nx * off, y + s * ny * off), ang


def valve(sh, name, pt, ang, layer="ARMATURY", scale=1.0):
    sh.insert(name, pt[0], pt[1], layer, rot=ang, sx=scale, sy=scale)


RADS = []   # (č., místnost, délka mm) pro výpis otopných těles

RAD_VYROBCE = "AIRFEL"      # dle ruční skici; změnit zde
RAD_H, RAD_D = 300, 100     # výška a hloubka OT typ 22 [mm]

# popisky u předmětů: (název, výrobce – návrh, š×h×v v mm)
FIXL = {
    "WC": ("WC kombi", "JIKA", "380×670×780"),
    "UMYV": ("Umyvadlo 600", "JIKA", "600×450×850"),
    "SPRCHA": ("Sprchový kout", "RAVAK", "900×900×1950"),
    "VANA": ("Vana akrylátová", "RAVAK", "1700×750×440"),
    "PRACKA": ("Pračka", "BOSCH", "600×600×850"),
    "DREZ": ("Dřez dvoudřezový", "FRANKE", "800×600×900"),
    "SPORAK": ("Plynový sporák", "MORA", "600×600×850"),
    "LEDNICE": ("Lednice s mraz.", "BOSCH", "600×650×1850"),
    "KOTEL": ("Plynový kotel kond.", "VAILLANT, do 24 kW", "400×300×700"),
}


def callout(sh, blk, x, y, align=TA.MIDDLE_LEFT, lead=None, layer="SANITA", lines=None):
    """Popisek předmětu: 3 řádky (název / výrobce / rozměry) od bodu x,y dolů; lead = lomená čára od předmětu k textu."""
    for i, t in enumerate(lines or FIXL[blk]):
        sh.text(t, x, y - i * 0.105, 70, layer, align)
    if lead:
        sh.poly(lead, layer, False)
        sh.circle(lead[0], 0.025, layer)


def rad_label(sh, wall, face, pos, length, n, dx=0.0):
    """Popisek OT mezi tělesem a potrubím: číslo + výrobce / typ / rozměry."""
    L = round(length * 1000)
    lines = (f"OT{n} – {RAD_VYROBCE}", f"VK 22-{RAD_H}-{L}", f"{RAD_H}×{L}×{RAD_D}")
    for i, t in enumerate(lines):
        if wall == "S":
            x, y, rot = pos + dx, face + 0.40 - i * 0.105, 0
        elif wall == "N":
            x, y, rot = pos + dx, face - 0.40 - i * 0.105, 0
        else:                                   # W: u ložnice/obýváku mezi OT a stoupačkou, u koupelen za potrubím
            x, y, rot = face + (0.17 if face < 1 else 0.47) + i * 0.105, pos, 90
        sh.text(t, x, y, 70, "RADIATORY", TA.MIDDLE_CENTER, rot)




def radiator(sh, wall, face, pos, length, supply, ret, kind="RAD", room="", ldx=0.0):
    """Radiátor u zdi + napojení: přívod na menším konci (TRV), zpátečka na větším (REG), odvzdušnění."""
    sh.insert(kind, *wall_pt(wall, face, pos, 0), "RADIATORY", rot=WALL_ROT[wall], sx=length, sy=1)
    a0, a1 = pos - length / 2, pos + length / 2
    vrot = 90 if wall in ("S", "N") else 0
    for a, which, line, vname in ((a0 - 0.1, "S", supply, "TRV"), (a1 + 0.1, "R", ret, "REG")):
        m = wall_pt(wall, face, a, 0.05)
        npt = nearest_points(line, Point(m))[0]
        end = wall_pt(wall, face, a0 if which == "S" else a1, 0.05)
        lay = "TOPENI_PRIVOD" if which == "S" else "TOPENI_ZPATECKA"
        sh.poly([(npt.x, npt.y), m, end], lay, False)
        vp_ = wall_pt(wall, face, a, 0.22)
        valve(sh, vname, vp_, vrot)
    valve(sh, "ODV", wall_pt(wall, face, a0 + 0.07, 0.05), 0)
    RADS.append((len(RADS) + 1, room, round(length * 1000)))
    rad_label(sh, wall, face, pos, length, len(RADS), ldx)


def gas_pipe(sh, pts, dn=None):
    sh.poly(pts, "PLYN", False)


def label(sh, s, x, y, h=90, rot=0, layer="POPIS", align=TA.MIDDLE_CENTER):
    sh.text(s, x, y, h, layer, align, rot)


# ---------------------------------------------------------------- podlaží 1.NP
RAD_COUNT = {}


def count_rad(floor, n=1):
    RAD_COUNT[floor] = RAD_COUNT.get(floor, 0) + n


def floor1(sh):
    W = build_walls(sh, WALLS_1, OPEN_1)
    draw_openings(sh, OPEN_1)
    stairs(sh, upper=False)

    # --- ložnice 4 (host)
    bed(sh, 0.45, 2.55, 2.45, 4.15, "W")
    furn(sh, 2.55, 4.075, 3.7, 4.65 - 0.0, "skříň")
    furn(sh, 0.45, 0.45, 1.05, 1.65, "stůl")
    # --- hala
    furn(sh, 6.55, 0.45, 7.25, 0.85, "šatní sk.", 70)
    # --- koupelna 1
    sh.insert("WC", *wall_pt("N", 2.525, 9.0, 0), "SANITA", rot=WALL_ROT["N"])
    sh.insert("SPRCHA", 9.7, 1.625, "SANITA")
    sh.insert("UMYV", *wall_pt("S", 0.4, 8.9, 0), "SANITA", rot=0)
    sh.insert("PRACKA", *wall_pt("S", 0.4, 10.2, 0), "SANITA", rot=0)
    # --- obývák
    furn(sh, 1.4, 4.95, 3.0, 5.35, "TV")
    furn(sh, 1.2, 7.7, 3.4, 8.55, "pohovka")
    furn(sh, 1.7, 6.1, 2.9, 6.8, None)
    furn(sh, 4.4, 7.7, 5.15, 8.5, "křeslo", 60)
    # --- kuchyň + jídelna
    sh.insert("LEDNICE", *wall_pt("S", 4.925, 7.55, 0), "SANITA", rot=0)
    furn(sh, 8.2, 4.925, 8.8, 5.525, None)
    sh.insert("SPORAK", *wall_pt("S", 4.925, 9.1, 0), "SANITA", rot=0)
    furn(sh, 9.4, 4.925, 10.0, 5.525, None)
    furn(sh, 10.0, 4.925, 10.6, 5.525, None)
    sh.insert("DREZ", *wall_pt("E", 10.6, 6.4, 0), "SANITA", rot=WALL_ROT["E"])
    furn(sh, 10.0, 6.8, 10.6, 7.4, None)
    table_chairs(sh, 6.3, 7.55, 8.1, 8.45, nx=3)
    C = TA.MIDDLE_CENTER; R = TA.MIDDLE_RIGHT
    callout(sh, "DREZ", 9.9, 6.55, R)
    callout(sh, "SPORAK", 9.1, 6.0, C)
    callout(sh, "LEDNICE", 7.55, 6.2, C)
    callout(sh, "KOTEL", 11.3, 3.95, lead=[(10.55, 3.5), (11.25, 3.9)])
    callout(sh, "SPRCHA", 11.3, 2.45, lead=[(10.5, 2.35), (11.25, 2.35)])
    callout(sh, "WC", 8.3, 1.62, lead=[(8.85, 2.0), (8.55, 1.68)])
    callout(sh, "UMYV", 8.9, -0.25, C, lead=[(8.9, 0.5), (8.9, -0.17)])
    callout(sh, "PRACKA", 10.2, -0.25, C, lead=[(10.2, 0.5), (10.2, -0.17)])

    # --- tech. místnost: rozdělovač, kotel, EN
    rz = (8.0, 3.0)
    sh.insert("ROZD", rz[0], rz[1], "ARMATURY", rot=0, sx=0.6, sy=1)
    boiler_y = 3.35
    sh.insert("KOTEL", *wall_pt("E", 10.6, boiler_y, 0), "ARMATURY", rot=WALL_ROT["E"])

    # === TOPENÍ: kotel -> rozdělovač
    K = [(10.45, 3.15), (10.45, 3.0), (8.3, 3.0)]
    draw_pair(sh, K)
    for dist, nm, wh in ((0.45, "KK", "S"), (0.45, "KK", "R"), (0.80, "CERP", "S"), (0.80, "FILTR", "R"),
                         (1.15, "PV", "S"), (1.45, "ODV", "S"), (1.45, "VYP", "R"), (1.95, "KK", "S"), (1.95, "KK", "R")):
        pt, ang = on_pair(K, 0.15 + dist, wh)
        if nm in ("ODV",):
            valve(sh, nm, pt, 0)
        elif nm == "VYP":
            valve(sh, nm, pt, 0)
        else:
            valve(sh, nm, pt, ang)
    sh.insert("EN", 8.85, 2.86, "ARMATURY", sx=1, sy=1)
    sh.line((8.85, 2.985), (8.85, 3.0), "TOPENI_PRIVOD")

    # === TOPENÍ: okruhy
    # A: kuchyň + jídelna
    A = [(8.15, 3.05), (8.15, 9.35), (9.9, 9.35)]
    A2 = [(6.8, 9.35), (8.15, 9.35)]
    B = [(8.15, 5.70), (1.0, 5.70), (1.0, 9.35), (2.9, 9.35)]
    C = [(7.7, 3.0), (7.15, 3.0), (7.15, 0.95), (1.1, 0.95)]
    CB = [(7.85, 2.95), (7.85, 1.6)]
    RIS = [(RX, 3.05), (RX, RY)]
    sA = draw_pair(sh, A, last=("N", 9.6, 9.2, 0.8)); sA2 = draw_pair(sh, A2, last=("N", 9.6, 7.5, 1.0), free="start"); sB = draw_pair(sh, B, last=("N", 9.6, 1.9, 1.0)); sC = draw_pair(sh, C, last=("S", 0.4, 1.9, 1.2))
    sCB = draw_pair(sh, CB, last=("W", 7.525, 2.05, 0.6)); sR = draw_pair(sh, RIS)
    radiator(sh, "N", 9.6, 9.2, 0.8, *[LineString(A).offset_curve(D, join_style=2), LineString(A).offset_curve(-D, join_style=2)], room="1.06")
    radiator(sh, "N", 9.6, 7.5, 1.0, LineString(A2).offset_curve(D, join_style=2), LineString(A2).offset_curve(-D, join_style=2), room="1.06", ldx=-0.15)
    radiator(sh, "N", 9.6, 1.9, 1.0, LineString(B).offset_curve(D, join_style=2), LineString(B).offset_curve(-D, join_style=2), room="1.05")
    radiator(sh, "W", 0.4, 6.9, 1.0, LineString(B).offset_curve(D, join_style=2), LineString(B).offset_curve(-D, join_style=2), room="1.05")
    radiator(sh, "S", 0.4, 5.9, 0.8, LineString(C).offset_curve(D, join_style=2), LineString(C).offset_curve(-D, join_style=2), room="1.01")
    radiator(sh, "S", 0.4, 1.9, 1.2, LineString(C).offset_curve(D, join_style=2), LineString(C).offset_curve(-D, join_style=2), room="1.02")
    radiator(sh, "W", 7.525, 2.05, 0.6, LineString(CB).offset_curve(D, join_style=2), LineString(CB).offset_curve(-D, join_style=2), room="1.03")
    count_rad(1, 7)
    # uzávěry okruhů u rozdělovače + stoupačka
    for pts, dist in ((A, 0.25), (C, 0.3), (CB, 0.25), (RIS, 0.25)):
        for wh in ("S", "R"):
            pt, ang = on_pair(pts, dist, wh)
            valve(sh, "KK", pt, ang)
    riser_sym(sh, True)
    label(sh, "S1 nahoru 2.NP", 8.3, 4.32, 75, 0, "POPIS", TA.MIDDLE_LEFT)
    sleeves(sh, W, (K, A, A2, B, C, CB, RIS))

    # === PLYN: od hranice pozemku (pilíř s armaturami) přes zemní HDPE 25 ke kotli a sporáku
    PX, py = 14.0, 4.45                      # hranice pozemku, osa přípojky
    sh.line((PX, -1.5), (PX, 10.9), "POZEMEK", None)
    label(sh, "HRANICE POZEMKU", PX + 0.2, 8.4, 100, 90, "POZEMEK")
    sh.rect(PX - 1.5, py - 0.2, PX, py + 0.2, "PLYN", 35)          # pilíř 1500 x 400 (x 600 výška)
    label(sh, "plynový pilíř 1500×400×600", PX - 0.75, py + 0.42, 85, 0, "PLYN")
    sh.line((PX + 0.45, py), (PX - 1.5, py), "PLYN", None)          # od ulice přes pilíř
    sh.line((PX + 0.45, py), (PX, py), "PLYN", None, "GAS_PE_LINE")
    label(sh, "z ulice (STL)", PX + 0.3, 3.0, 85, 90, "PLYN")
    for x, blk, sc, txt in ((13.85, "KK", 1.0, "KK 32"), (13.55, "FILTR", 1.0, "filtr plynu"),
                            (13.2, "REGPLYN", 1.0, "regulátor tlaku plynu"), (12.85, "PLYNOMER", 0.8, "plynoměr G4"),
                            (12.6, "KK", 1.0, "KK 25 = HUP")):
        sh.insert(blk, x, py, "ARMATURY_PLYN", rot=0, sx=sc, sy=sc)
        label(sh, txt, x, py - 0.32, 85, 90, "PLYN", TA.MIDDLE_RIGHT)
    sh.line((PX - 1.5, py), (11.1, py), "PLYN", None, "GAS_PE_LINE")      # zemní HDPE 25, hl. 0,8 m
    label(sh, "HDPE 25 (zemní, hl. 0,8 m)", 11.8, py + 0.17, 80, 0, "PLYN")
    sh.insert("PRECHOD", 11.1, py, "ARMATURY_PLYN")
    label(sh, "PE/ocel", 11.1, py - 0.2, 75, 90, "PLYN", TA.MIDDLE_RIGHT)
    for dy in (-0.07, 0.07):                                          # chránička ve zdi
        sh.line((11.0, py + dy), (10.6, py + dy), "PLYN", 13, "CONTINUOUS")
    G1 = [(11.0, py), (9.1, py)]
    gas_pipe(sh, G1)
    sh.insert("KK", 10.3, py, "ARMATURY_PLYN", rot=0)
    G2 = [(9.1, 4.45), (9.1, 5.1)]
    G3 = [(9.1, 4.45), (9.1, boiler_y), (10.3, boiler_y)]
    gas_pipe(sh, G2); gas_pipe(sh, G3)
    sh.insert("KK", 9.1, 4.58, "ARMATURY_PLYN", rot=90)
    sh.insert("FLEX", 9.1, 5.0, "ARMATURY_PLYN", rot=90)
    sh.insert("KK", 9.75, boiler_y, "ARMATURY_PLYN", rot=0)
    sh.circle((9.1, 4.45), 0.04, "PLYN")
    label(sh, "ocel DN 25", 9.7, 4.62, 80, 0, "PLYN")
    label(sh, "DN 15", 9.28, 3.95, 75, 90, "PLYN")
    label(sh, "DN 15", 9.55, 3.5, 75, 0, "PLYN")

    # --- popisy
    dims_plan(sh)
    section_marks(sh)
    room_labels(sh, ROOMS_1, 1)


def floor2(sh):
    W = build_walls(sh, WALLS_2, OPEN_2)
    draw_openings(sh, OPEN_2)
    stairs(sh, upper=True)

    # nábytek
    furn(sh, 1.5, 4.05, 3.7, 4.65, "skříň")
    bed(sh, 0.45, 2.7, 2.45, 3.6, "W")
    furn(sh, 0.45, 0.45, 1.05, 1.65, "stůl")
    bed(sh, 8.4, 4.925, 10.4, 5.825, "E")
    furn(sh, 10.0, 6.4, 10.6, 7.6, "stůl")
    furn(sh, 7.475, 7.4, 8.075, 9.0, "skříň")
    bed(sh, 0.45, 6.5, 2.45, 8.1, "W")
    furn(sh, 2.5, 6.5, 2.9, 6.9, None); furn(sh, 2.5, 7.7, 2.9, 8.1, None)
    furn(sh, 0.6, 4.925, 3.6, 5.525, "šatní skříň")
    furn(sh, 9.9, 3.1, 10.55, 4.55, "police")
    # koupelna 2
    sh.insert("WC", *wall_pt("N", 2.525, 8.55, 0), "SANITA", rot=WALL_ROT["N"])
    sh.insert("VANA", 8.85, 1.775, "SANITA")
    sh.insert("SPRCHA", 9.7, 0.4, "SANITA")
    sh.insert("UMYV", *wall_pt("S", 0.4, 8.6, 0), "SANITA", rot=0, sx=0.9)
    sh.insert("UMYV", *wall_pt("S", 0.4, 9.2, 0), "SANITA", rot=0, sx=0.9)
    C = TA.MIDDLE_CENTER
    callout(sh, "WC", 8.3, 1.62, lead=[(8.5, 1.9), (8.45, 1.68)])
    callout(sh, "VANA", 9.7, 2.26, C)
    callout(sh, "UMYV", 8.9, -0.25, C, lead=[(8.6, 0.5), (8.65, -0.17)])
    sh.poly([(9.2, 0.5), (9.15, -0.17)], "SANITA", False); sh.circle((9.2, 0.5), 0.025, "SANITA")
    callout(sh, "SPRCHA", 10.2, -0.25, C, lead=[(10.15, 0.5), (10.15, -0.17)])

    # --- topení 2.NP
    RIS_P = (RX, RY)
    U1 = [RIS_P, (7.15, RY), (7.15, 0.95), (1.1, 0.95)]
    U2 = [(RX, RY - 0.30), (7.85, RY - 0.30), (7.85, 1.6)]
    U3 = [RIS_P, (RX, 9.35), (9.9, 9.35)]
    U4 = [(1.2, 9.35), (RX, 9.35)]
    for pts, lst, fr in ((U1, ("S", 0.4, 1.9, 1.2), "end"), (U2, ("W", 7.525, 2.05, 0.6), "end"),
                         (U3, ("N", 9.6, 9.2, 0.8), "end"), (U4, ("N", 9.6, 1.9, 1.0), "start")):
        draw_pair(sh, pts, last=lst, free=fr)

    def off(pts):
        return LineString(pts).offset_curve(D, join_style=2), LineString(pts).offset_curve(-D, join_style=2)

    radiator(sh, "S", 0.4, 5.9, 0.8, *off(U1), room="2.01")
    radiator(sh, "S", 0.4, 1.9, 1.2, *off(U1), room="2.02")
    radiator(sh, "W", 7.525, 2.05, 0.6, *off(U2), room="2.03")
    radiator(sh, "N", 9.6, 9.2, 0.8, *off(U3), room="2.05")
    radiator(sh, "N", 9.6, 6.4, 0.8, *off(U4), room="2.07")
    radiator(sh, "N", 9.6, 3.7, 0.8, *off(U4), room="2.06")
    radiator(sh, "N", 9.6, 1.9, 1.0, *off(U4), room="2.06")
    count_rad(2, 7)
    # napojení větví na stoupačku (S = přívod vlevo, R = zpátečka vpravo od osy stoupačky)
    xs, xr, d = RX - D, RX + D, 0.30
    sh.poly([(xs, RY), (xs, RY - d + D), (RX, RY - d + D)], "TOPENI_PRIVOD", False)
    sh.poly([(xr, RY), (xr, RY - d - D)], "TOPENI_ZPATECKA", False, None, "CONTINUOUS")
    sh.poly([(xr, RY), (xr, RY + D), (RX, RY + D)], "TOPENI_ZPATECKA", False, None, "CONTINUOUS")
    riser_sym(sh, False)
    label(sh, "S1 dolů 1.NP", 8.05, 4.1, 75, 0, "POPIS", TA.MIDDLE_LEFT)
    sleeves(sh, W, (U1, U2, U3, U4))
    for pts, dist in ((U1, 0.80), (U2, 0.55), (U3, 0.80)):
        for wh in ("S", "R"):
            pt, ang = on_pair(pts, dist, wh)
            valve(sh, "KK", pt, ang)

    dims_plan(sh)
    section_marks(sh)
    room_labels(sh, ROOMS_2, 2)


def dims_plan(sh):
    # řetězec os + celkový rozměr: jih a západ
    sh.dim((0, -1.0), (0.2, 0.2), (3.8, 0.2), 0)
    sh.dim((0, -1.0), (3.8, 0.2), (7.4, 0.2), 0)
    sh.dim((0, -1.0), (7.4, 0.2), (10.8, 0.2), 0)
    sh.dim((0, -1.75), (0.0, 0.0), (11.0, 0.0), 0)
    sh.dim((-1.0, 0), (0.2, 0.2), (0.2, 4.8), 90)
    sh.dim((-1.0, 0), (0.2, 4.8), (0.2, 9.8), 90)
    sh.dim((-1.75, 0), (0.0, 0.0), (0.0, 10.0), 90)
    sh.insert("SEVER", -1.0, 10.8, "POPIS", sx=0.6, sy=0.6)


def room_labels(sh, rooms, floor):
    out = []
    for rid, name, rect, thk, mat, pos in rooms:
        pg = room_poly((rid, name, rect, thk), floor)
        a = pg.area
        out.append((rid, name, a, mat))
        x, y = pos
        lines = LABEL_SHORT.get(rid, name.split(" (")[0])
        sh.text(rid, x, y + 0.24, 130, "MISTNOSTI")
        sh.text(lines, x, y, 125, "MISTNOSTI")
        sh.text(fmt_area(a), x, y - 0.24, 115, "MISTNOSTI")
    return out


# ---------------------------------------------------------------- řez A–A (v ose x = 4,5 m, pohled na západ)
PITCH = 30.0


SEC_Y = 3.28          # rovina řezu A–A: rovnoběžná s osou x, vede kotlem a technickou místností, pohled k jihu


def U(x):
    return 11.0 - x   # pohled k jihu: východ je vlevo


def sleeves(sh, walls, routes):
    """Chráničky tam, kde potrubí prochází zdí."""
    for r in routes:
        x = LineString(r).intersection(walls)
        for g in ([x] if x.geom_type == "LineString" else list(getattr(x, "geoms", []))):
            if g.geom_type == "LineString" and g.length > 0.05:
                sh.poly(list(g.buffer(0.09, cap_style=2).exterior.coords), "ARMATURY", True, 13)


def section_marks(sh):
    """Krátké značky řezu jen mimo budovu (bez čáry přes půdorys)."""
    y = SEC_Y
    for xs, xe in ((-0.7, -0.2), (11.2, 11.7)):
        sh.line((xs, y), (xe, y), "KOTY", 50)
        xa = xs if xs < 0 else xe
        sh.line((xa, y), (xa, y - 0.4), "KOTY", 35)
        sh.poly([(xa, y - 0.42), (xa - 0.07, y - 0.25), (xa + 0.07, y - 0.25)], "KOTY", True, 18)
        sh.text("A", xa, y - 0.65, 160, "KOTY")


def rad_front(sh, x0, x1, zb, n):
    """Otopné těleso na jižní stěně (pohled zepředu) s ventilem, šroubením, odvzdušněním a popisem."""
    u0, u1 = U(x1), U(x0)
    L = round((x1 - x0) * 1000)
    sh.rect(u0, zb + 0.25, u1, zb + 0.55, "RADIATORY", 25)
    for z in (zb + 0.35, zb + 0.45):
        sh.line((u0, z), (u1, z), "RADIATORY", 9)
    sh.poly([(u1 + 0.1, zb), (u1 + 0.1, zb + 0.30), (u1, zb + 0.30)], "TOPENI_PRIVOD", False)
    sh.poly([(u0 - 0.1, zb), (u0 - 0.1, zb + 0.30), (u0, zb + 0.30)], "TOPENI_ZPATECKA", False)
    sh.insert("TRV", u1 + 0.1, zb + 0.15, "ARMATURY", rot=90)
    sh.insert("REG", u0 - 0.1, zb + 0.15, "ARMATURY", rot=90)
    sh.insert("ODV", u1 - 0.07, zb + 0.62, "ARMATURY")
    for i, t in enumerate((f"OT{n} – {RAD_VYROBCE}", f"VK 22-{RAD_H}-{L}", f"{RAD_H}×{L}×{RAD_D}")):
        sh.text(t, (u0 + u1) / 2, zb + 0.80 - i * 0.105, 70, "RADIATORY")


def win_front(sh, x0, x1, zb):
    u0, u1 = U(x1), U(x0)
    sh.rect(u0, zb + 0.9, u1, zb + 2.1, "OKNA", 25); sh.rect(u0 + 0.05, zb + 0.95, u1 - 0.05, zb + 2.05, "OKNA", 13)
    sh.line(((u0 + u1) / 2, zb + 0.9), ((u0 + u1) / 2, zb + 2.1), "OKNA", 13)


def section(sh):
    """Řez A–A skrz kotel. sh.P(u, z): vodorovně u = 11,0 − x (pohled k jihu, východ vlevo), svisle výška v m (±0,000 = podlaha 1.NP)."""
    z2, zt, slab = FLOOR_H, 2 * FLOOR_H, 0.28
    t = math.tan(math.radians(PITCH))
    zr0 = zt - 0.15 + (SEC_Y + 0.5) * t                      # spodní líc střechy v rovině řezu
    parts = [box(0, -0.30, 0.4, zr0), box(10.6, -0.30, 11.0, zr0),                         # štítové zdi
             box(3.475, 0, 3.725, z2 - slab), box(3.475, z2, 3.725, zt - slab),            # nosná zeď x = 7,4
             box(7.125, 0, 7.275, z2 - slab), box(7.125, z2, 7.275, zt - slab),            # příčka x = 3,8
             box(0, z2 - slab, 11, z2), box(0, zt - slab, 11, zt)]                         # stropy
    walls = unary_union(parts)
    walls = walls.difference(box(U(6.05), z2 - slab - 0.01, U(3.95), z2 + 0.01))          # otvor schodiště
    walls = walls.difference(box(-0.05, 1.80, 0.45, 2.00))                                 # prostup odkouření
    sh.hatch_poly(walls, "REZ_VYPLN", "ANSI31", 40)
    sh.outline_poly(walls, "REZ", 50)
    for uc, w in ((0.2, 0.6), (10.8, 0.6), (3.6, 0.5), (7.2, 0.5)):                        # základové pasy
        f = box(uc - w / 2, -1.05, uc + w / 2, -0.30)
        sh.hatch_poly(f, "REZ_VYPLN", "ANSI37", 40); sh.outline_poly(f, "REZ", 35)
    fl = box(0.4, -0.30, 10.6, 0.0)
    sh.hatch_poly(fl, "REZ_VYPLN", "ANSI33", 40); sh.outline_poly(fl, "REZ", 25)
    sh.line((0.4, 0.0), (10.6, 0.0), "REZ", 50)
    for a, b in ((-1.6, 0.0), (11.0, 12.6)):                                                # terén
        sh.line((a, -0.15), (b, -0.15), "REZ", 35)
        for i in range(8):
            x = a + 0.1 + i * 0.2
            if x < b - 0.1: sh.line((x, -0.15), (x - 0.1, -0.3), "REZ", 13)
    # schodišťová ramena řezaná v rovině řezu
    for u0_, u1_, za, zb_ in ((U(4.95), U(3.95), 1.02, 1.167), (U(6.05), U(5.05), 2.05, 2.333)):
        f = box(u0_, za, u1_, zb_)
        sh.hatch_poly(f, "REZ_VYPLN", "ANSI37", 30); sh.outline_poly(f, "REZ", 25)
    for x in (3.95, 6.05):                                                                  # zábradlí otvoru ve 2.NP
        sh.rect(U(x) - 0.02, z2, U(x) + 0.02, z2 + 1.0, "SCHODY", 25)
    # střecha v rovině řezu
    rf = box(-0.5, zr0, 11.5, zr0 + 0.22)
    sh.hatch_poly(rf, "REZ_VYPLN", "ANSI31", 40); sh.outline_poly(rf, "REZ", 35)
    # výškové kóty
    for z, s_ in ((-0.15, "-0,150 terén"), (0.0, "±0,000"), (z2, "+3,000"), (zt, "+6,000")):
        sh.poly([(11.25, z), (11.4, z + 0.13), (11.1, z + 0.13)], "KOTY", True, 18)
        sh.line((11.0, z), (12.6, z), "KOTY", 13)
        sh.text(s_, 11.45, (z - 0.30) if z < -0.1 else (z + 0.07), 110, "KOTY", TA.BOTTOM_LEFT)
    sh.dim((0, -1.7), (0.2, -1.05), (3.6, -1.05), 0)
    sh.dim((0, -1.7), (3.6, -1.05), (7.2, -1.05), 0)
    sh.dim((0, -1.7), (7.2, -1.05), (10.8, -1.05), 0)
    sh.dim((0, -2.4), (0.0, -1.05), (11.0, -1.05), 0)
    # --- co je vidět za rovinou řezu (jižní stěna): okna, dveře, otopná tělesa
    for zb in (0.0, z2):
        win_front(sh, 1.3, 2.7, zb)
        rad_front(sh, 1.3, 2.5, zb, 6 if zb == 0 else 9)
        rad_front(sh, 5.5, 6.3, zb, 5 if zb == 0 else 8)
    r_ = lambda u0_, z0_, u1_, z1_, lay="DVERE", lw_=25: sh.rect(u0_, z0_, u1_, z1_, lay, lw_)
    r_(U(5.3), 0.0, U(4.3), 2.1); sh.text("vstupní dveře", (U(5.3) + U(4.3)) / 2, 1.05, 80, "DVERE", rot=90)
    win_front(sh, 4.3, 5.3, z2)
    # --- technická místnost 1.04: kotel, odkouření, armatury, rozdělovač (výšky: přívod 1,35; zpátečka 1,05; plyn 1,52)
    zb0, zb1, zT1, zT2, zG, zR = 1.60, 2.30, 1.35, 1.05, 1.52, 1.20
    sh.hatch_poly(box(0.4, zb0, 0.7, zb1), "REZ_VYPLN", "ANSI37", 25)
    sh.rect(0.4, zb0, 0.7, zb1, "ARMATURY", 50)
    sh.text("KOTEL", 0.55, (zb0 + zb1) / 2, 60, "ARMATURY", rot=90)
    for z in (1.85, 1.95):
        sh.line((-0.2, z), (0.4, z), "ARMATURY", 35)
    sh.line((-0.2, 1.83), (-0.2, 1.97), "ARMATURY", 35)
    callout(sh, "KOTEL", -0.15, 2.25, TA.MIDDLE_RIGHT, lead=[(0.45, 2.2), (-0.1, 2.2)],
            lines=("Kondenzační plynový kotel", "VAILLANT, do 24 kW", "400×300×700"))
    sh.text("odkouření 60/100", -0.3, 1.9, 70, "SANITA", TA.MIDDLE_RIGHT)
    sh.poly([(0.58, zb0), (0.58, zT1), (2.7, zT1)], "TOPENI_PRIVOD", False)
    sh.poly([(0.50, zb0), (0.50, zT2), (2.7, zT2)], "TOPENI_ZPATECKA", False)
    sh.poly([(0.66, zb0), (0.66, zG), (1.9, zG), (1.9, 2.45)], "PLYN", False)
    sh.insert("KK", 1.25, zG, "ARMATURY_PLYN")
    for u_, nm in ((1.00, "KK"), (1.35, "CERP"), (1.70, "PV"), (2.00, "ODV"), (2.50, "KK")):
        sh.insert(nm, u_, zT1, "ARMATURY")
    for u_, nm in ((1.00, "KK"), (1.35, "FILTR"), (2.00, "VYP"), (2.50, "KK")):
        sh.insert(nm, u_, zT2, "ARMATURY")
    for u_, txt in ((1.00, "KK DN 20 – kotel"), (1.35, "čerpadlo DN 25"), (1.70, "poj. ventil 2,5 bar"),
                    (2.00, "odvzdušnění DN 8"), (2.50, "KK DN 20")):
        sh.line((u_, zT1 + 0.06), (u_, zG - 0.05), "ARMATURY", 9)
        sh.text(txt, u_, 1.62, 70, "ARMATURY", TA.MIDDLE_LEFT, 90)
    for u_, txt in ((1.00, "KK DN 20"), (1.35, "filtr DN 25"), (2.00, "vyp. DN 15"), (2.50, "KK DN 20")):
        sh.line((u_, zT2 - 0.06), (u_, zT2 - 0.10), "ARMATURY", 9)
        sh.text(txt, u_, zT2 - 0.12, 70, "ARMATURY", TA.MIDDLE_RIGHT, 90)
    sh.insert("EN", 2.25, 0.62, "ARMATURY")
    sh.line((2.25, 0.74), (2.25, zT2), "TOPENI_ZPATECKA")
    sh.text("expanzní nádoba 18 l", 2.25, 0.34, 70, "ARMATURY")
    sh.insert("ROZD", 3.0, zR, "ARMATURY", sx=0.6)
    sh.line((2.7, zT1), (2.7, zR + 0.05), "TOPENI_PRIVOD"); sh.line((2.7, zT2), (2.7, zR - 0.05), "TOPENI_ZPATECKA")
    sh.text("rozdělovač", 3.0, 0.92, 70, "ARMATURY")
    sh.text("4 okruhy DN 25", 3.0, 0.82, 70, "ARMATURY")
    for u_, txt, ztop in ((2.80, "okruh A", 1.85), (2.95, "okruh CB", 1.85), (3.10, "okruh C", 1.85), (3.25, None, 3.6)):
        sh.line((u_ - 0.025, zR + 0.05), (u_ - 0.025, ztop), "TOPENI_PRIVOD")
        sh.line((u_ + 0.025, zR + 0.05), (u_ + 0.025, ztop), "TOPENI_ZPATECKA")
        sh.insert("KK", u_ - 0.025, 1.55, "ARMATURY", rot=90); sh.insert("KK", u_ + 0.025, 1.55, "ARMATURY", rot=90)
        if txt: sh.text(txt, u_, 1.92, 70, "ARMATURY", TA.MIDDLE_LEFT, 90)
    sh.text("stoupačka S1 – 2.NP", 3.40, 3.10, 70, "ARMATURY", TA.MIDDLE_LEFT, 90)
    for txt, u_, z in (("1.04 technická místnost", 0.5, 0.16), ("1.01 hala se schodištěm", 4.0, 2.55),
                       ("1.02 ložnice 4", 7.6, 2.55), ("2.04 šatna", 0.5, 5.55),
                       ("2.01 chodba", 4.0, 5.55), ("2.02 dětský pokoj 1", 7.6, 5.55)):
        sh.text(txt, u_, z, 100, "POPIS", TA.MIDDLE_LEFT)
    sh.text("podkroví (neobytné, nevyužité)", 5.5, 7.0, 110, "POPIS")
    sh.text("základové pasy 600 mm, hloubka 1,05 m – bez podsklepení", 5.5, -1.3, 100, "POPIS")
    sh.text("zdivo obvodové 400, nosné 250, příčky 150 mm; pohled k jihu", 5.5, -2.6, 100, "POPIS")


# ---------------------------------------------------------------- list A1 (papírový prostor, mm)
class Paper:
    def __init__(self, lay):
        self.l = lay

    def line(self, a, b, layer="LEGENDA", lw=None, lt=None):
        at = {"layer": layer, "linetype": lt or "CONTINUOUS"}     # papírový prostor: bez značek v čáře
        if lw: at["lineweight"] = lw
        if lt: at["ltscale"] = 1 / 50                            # vzorek čáry vypadá jako ve výřezu 1:50
        self.l.add_line(a, b, dxfattribs=at)

    def poly(self, pts, layer="LEGENDA", close=False, lw=None):
        at = {"layer": layer, "linetype": "CONTINUOUS"}
        if lw: at["lineweight"] = lw
        self.l.add_lwpolyline(pts, close=close, dxfattribs=at)

    def rect(self, x0, y0, x1, y1, layer="LEGENDA", lw=None):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, True, lw)

    def text(self, s, x, y, h=2.5, align=TA.MIDDLE_LEFT, layer="LEGENDA", rot=0):
        t = self.l.add_text(s, height=h, dxfattribs={"layer": layer, "style": FONT, "rotation": rot})
        t.set_placement((x, y), align=align)

    def block(self, name, x, y, layer, s=1 / 20, sx=None, rot=0):
        self.l.add_blockref(name, (x, y), dxfattribs={"layer": layer, "xscale": s if sx is None else s * sx,
                                                      "yscale": s, "rotation": rot})

    def circle(self, c, r, layer="LEGENDA"):
        self.l.add_circle(c, r, dxfattribs={"layer": layer})


ARM_INFO = [  # (blok, vrstva vložení, popis, DN / poznámka, měřítko symbolu, šířka X)
    ("PRECHOD", "ARMATURY_PLYN", "Přechodka PE / ocel (HDPE 25 / ocel)", "DN 25", 1 / 20, None),
    ("FILTR", "ARMATURY_PLYN", "Filtr plynu v pilíři", "DN 32", 1 / 20, None),
    ("REGPLYN", "ARMATURY_PLYN", "Regulátor tlaku plynu", "DN 25", 1 / 20, None),
    ("PLYNOMER", "ARMATURY_PLYN", "Plynoměr G4", "G4", 1 / 50, None),
    ("KK", "ARMATURY_PLYN", "Kulový kohout plynu (KK 32, KK 25 = HUP, spotřebiče)", "DN 15–32", 1 / 20, None),
    ("FLEX", "ARMATURY_PLYN", "Flexibilní plynová hadice ke sporáku", "DN 15", 1 / 35, None),
    ("SPORAK", "SANITA", "Plynový sporák (vařič) – spotřebič", "4 hořáky", 1 / 100, None),
    ("KOTEL", "ARMATURY", "Kondenzační plynový kotel (nástěnný, odkouření 60/100)", "do 24 kW", 1 / 110, None),
    ("ROZD", "ARMATURY", "Rozdělovač / sběrač topení (2 okruhy + stoupačka)", "DN 25", 1 / 20, 0.35),
    ("CERP", "ARMATURY", "Oběhové čerpadlo", "DN 25", 1 / 20, None),
    ("FILTR", "ARMATURY", "Filtr (lapač nečistot) na zpátečce", "DN 25", 1 / 20, None),
    ("PV", "ARMATURY", "Pojistný ventil 2,5 bar", "DN 15", 1 / 20, None),
    ("EN", "ARMATURY", "Expanzní nádoba", "18 l", 1 / 50, None),
    ("KK", "ARMATURY", "Kulový kohout topení (uzávěr okruhu / stoupačky)", "DN 20 / 15", 1 / 20, None),
    ("TRV", "ARMATURY", "Radiátorový ventil s termostatickou hlavicí", "DN 15", 1 / 20, None),
    ("REG", "ARMATURY", "Regulační šroubení radiátoru (zpátečka)", "DN 15", 1 / 20, None),
    ("ODV", "ARMATURY", "Odvzdušňovací ventil", "DN 8", 1 / 20, None),
    ("VYP", "ARMATURY", "Vypouštěcí kohout", "DN 15", 1 / 20, None),
    ("RAD", "RADIATORY", "Deskový radiátor AIRFEL VK 22-300-L", "typ 22", 1 / 20, 0.35),
]


def count_inserts(msp):
    cnt = {}
    for e in msp.query("INSERT"):
        k = (e.dxf.name, e.dxf.layer)
        cnt[k] = cnt.get(k, 0) + 1
    return cnt


def rooms_table(P, x0, ytop, w, data1, data2):
    cols = [x0, x0 + 14, x0 + 14 + 78, x0 + 14 + 78 + 22, x0 + w]
    rh = 6.0
    y = ytop
    P.text("LEGENDA MÍSTNOSTÍ", x0 + 1, y - 4, 3.8, TA.MIDDLE_LEFT)
    y -= 9
    hdr = ("č.", "Název místnosti", "Plocha", "Povrch podlahy")
    P.rect(cols[0], y - rh, cols[-1], y, lw=25)
    for i, h in enumerate(hdr):
        P.text(h, cols[i] + 1.2, y - rh / 2, 2.3)
    y -= rh
    tot = 0
    for title, data in (("1. NP", data1), ("2. NP", data2)):
        P.rect(cols[0], y - rh, cols[-1], y, lw=18)
        P.text(title, cols[0] + 1.2, y - rh / 2, 2.6)
        y -= rh
        sub = 0
        for rid, name, a, mat in data:
            P.rect(cols[0], y - rh, cols[-1], y, lw=13)
            P.text(rid, cols[0] + 1.2, y - rh / 2, 2.3)
            P.text(name, cols[1] + 1.2, y - rh / 2, 2.3)
            P.text(fmt_area(a), cols[3] - 1.5, y - rh / 2, 2.3, TA.MIDDLE_RIGHT)
            P.text(mat, cols[3] + 1.2, y - rh / 2, 2.0)
            y -= rh
            sub += a
        tot += sub
        P.rect(cols[0], y - rh, cols[-1], y, lw=18)
        P.text(f"Součet {title}", cols[1] + 1.2, y - rh / 2, 2.3)
        P.text(fmt_area(sub), cols[3] - 1.5, y - rh / 2, 2.3, TA.MIDDLE_RIGHT)
        y -= rh
    P.rect(cols[0], y - rh, cols[-1], y, lw=35)
    P.text("Užitná plocha celkem (čistá, bez zdí)", cols[0] + 1.2, y - rh / 2, 2.4)
    P.text(fmt_area(tot), cols[3] - 1.5, y - rh / 2, 2.5, TA.MIDDLE_RIGHT)
    y -= rh
    for c in cols[1:4]:
        P.line((c, ytop - 9), (c, y + rh), lw=13)
    P.text("Zastavěná plocha 11,00 × 10,00 m = 110,0 m²  |  hrubá podlahová plocha 220,0 m²", x0 + 1, y - 4, 2.1)
    return y - 8


def armatury_table(P, x0, ytop, w, counts):
    P.text("LEGENDA ZNAČEK A VÝPIS ARMATUR", x0 + 1, ytop - 4, 3.8)
    y = ytop - 9
    rh = 6.3
    cols = [x0, x0 + 24, x0 + w - 36, x0 + w - 12, x0 + w]
    P.rect(cols[0], y - 6, cols[-1], y, lw=25)
    for i, h in enumerate(("symbol", "název / popis", "DN, typ", "ks")):
        P.text(h, cols[i] + 1.2, y - 3, 2.2)
    y -= 6
    start = y
    rows = []
    for blk, lay, popis, dn, s, sx in ARM_INFO:
        n = counts.get((blk, lay), 0)
        rows.append((blk, lay, popis, dn, s, sx, n))
        P.rect(cols[0], y - rh, cols[-1], y, lw=9)
        P.block(blk, x0 + 12, y - rh / 2 - (0.0 if blk not in ("KOTEL", "SPORAK", "HUP", "PLYNOMER") else 0.0), lay, s=s, sx=sx)
        P.text(popis, cols[1] + 1.2, y - rh / 2, 1.95)
        P.text(dn, cols[2] + 1.0, y - rh / 2, 1.9)
        P.text(str(n), cols[3] + 6, y - rh / 2, 2.4, TA.MIDDLE_CENTER)
        y -= rh
    for c in cols[1:4]:
        P.line((c, start), (c, y), lw=9)
    # legenda čar
    y -= 5
    P.text("Legenda čar", x0 + 1, y - 2, 2.8)
    y -= 6
    for lay, lw_, txt, lt in (("STENY", 50, "stavební konstrukce (zdi) – řez", None),
                              ("PLYN", 50, "rozvod plynu, ocel (— GAS —)", "GAS_LINE"),
                              ("PLYN", 50, "rozvod plynu, zemní HDPE (— GAS PE —)", "GAS_PE_LINE"),
                              ("TOPENI_PRIVOD", 35, "topení – přívod (plná čára, červená)", None),
                              ("TOPENI_ZPATECKA", 35, "topení – zpátečka (čárkovaná, modrá)", "DASHED_MM"),
                              ("POZEMEK", 25, "hranice pozemku", "DASHDOT_MM")):
        P.line((x0 + 2, y), (x0 + 30, y), lay, lw_, lt)
        P.text(txt, x0 + 33, y, 2.1)
        y -= 5.2
    return y


def notes_block(P, x0, ytop):
    P.text("POZNÁMKY A PŘEDPOKLADY", x0 + 1, ytop - 3, 3.4)
    notes = [
        "1) Výškový systém: ±0,000 = čistá podlaha 1.NP; výška podlaží 3,00 m; světlá výška 2,72 m.",
        "2) Zdivo: obvodové 400 mm, vnitřní nosné 250 mm, příčky 150 mm; stropy 280 mm. Bez podsklepení.",
        "3) Schodiště dvouramenné: 18 stupňů 167/280 mm, šířka ramene 1,00 m (otvor ve stropě 2,10 × 3,24 m).",
        "4) Vodovod a kanalizace nejsou řešeny (dle zadání); sanitární předměty jsou jen symboly.",
        "5) Plyn: přípojka z ulice na východní straně, HUP v pilíři, plynoměr G4, kotel + sporák.",
        "    Potrubí a revize dle TPG 704 01 a ČSN EN 1775 – navrhuje a reviduje oprávněná osoba.",
        "6) Topení: dvoutrubkový systém, radiátory s TRV; stoupačka S1 vede z technické místnosti do šatny.",
        "7) Zjednodušená studie. Statiku (nosné zdi, průvlak nad TM/šatnou) a TZB ověří projektant.",
        "8) Potrubí je značeno typem čáry: plyn — GAS —, zemní HDPE — GAS PE —; topení: přívod plná čára, zpátečka čárkovaná.",
        "9) Zařizovací předměty a OT jsou popsány přímo ve výkrese (název, výrobce, š×h×v v mm); výrobci jsou návrh.",
    ]
    y = ytop - 9
    for n in notes:
        P.text(n, x0 + 1, y, 1.95)
        y -= 4.4
    return y


def title_block(P, x0, y0, x1, y1):
    P.rect(x0, y0, x1, y1, "RAMECEK", 50)
    rows = [("Stavba", "Rodinný dům – studie (2 NP, bez podsklepení)"),
            ("Obsah", "Půdorysy 1.NP, 2.NP, řez A–A, schéma plynu a topení"),
            ("Stupeň", "Zjednodušený stavební výkres (studie)"),
            ("Měřítko", "1 : 50   (schéma bez měřítka)"),
            ("Formát", "A1 (841 × 594), tisk 100 %"),
            ("Datum", "30. 11. 2026"),
            ("Výkres č.", "01")]
    h = (y1 - y0) / len(rows)
    for i, (k, v) in enumerate(rows):
        y = y1 - (i + 1) * h
        P.line((x0, y), (x1, y), "RAMECEK", 18)
        P.text(k, x0 + 2, y + h / 2, 2.2)
        P.text(v, x0 + 24, y + h / 2, 2.7 if i < 2 else 2.5)
    P.line((x0 + 22, y0), (x0 + 22, y1), "RAMECEK", 18)


def schema(P, x0, y0, x1, y1, rad_counts):
    """Schéma plynu a topení (bez měřítka)."""
    P.rect(x0, y0, x1, y1, "RAMECEK", 25)
    P.text("SCHÉMA PLYNOVÉHO ROZVODU A TOPENÍ  (bez měřítka)", x0 + 3, y1 - 5, 3.6)
    s = 1 / 20
    # ---------- PLYN
    gx = x0 + 62
    P.text("PLYN", x0 + 5, y1 - 13, 3.0)
    yp = [y1 - 28, y1 - 40, y1 - 53, y1 - 67, y1 - 81]
    yy = {"T": y1 - 112, "KK": y1 - 126, "FLX": y1 - 144, "SP": y1 - 162}
    P.line((gx, y1 - 19), (gx, yy["T"]), "PLYN", 50)
    P.rect(gx - 13, yp[-1] - 7, gx + 13, yp[0] + 7, "PLYN", 35)
    P.text("z ulice (STL)", gx + 3, y1 - 19, 2.0, TA.MIDDLE_LEFT, "PLYN")
    P.text("pilíř 1500×400×600", gx - 16, yp[0] + 3, 2.0, TA.MIDDLE_RIGHT)
    P.text("na hranici pozemku", gx - 16, yp[0] - 1, 2.0, TA.MIDDLE_RIGHT)
    for y_, blk, sc, txt in ((yp[0], "KK", 1 / 14, "KK 32"), (yp[1], "FILTR", 1 / 14, "filtr plynu"),
                             (yp[2], "REGPLYN", 1 / 14, "regulátor tlaku plynu"), (yp[3], "PLYNOMER", 1 / 25, "plynoměr G4"),
                             (yp[4], "KK", 1 / 14, "KK 25 = HUP")):
        P.block(blk, gx, y_, "ARMATURY_PLYN", s=sc, rot=90 if blk in ("KK", "FILTR") else 0)
        P.text(txt, gx + 17, y_, 2.1)
    P.block("PRECHOD", gx, y1 - 95, "ARMATURY_PLYN", s=1 / 14)
    P.text("přechodka PE/ocel", gx + 7, y1 - 95, 2.0)
    P.text("HDPE 25 (zemní)", gx - 4, y1 - 89, 2.0, TA.MIDDLE_RIGHT, "PLYN")
    P.text("ocel DN 25", gx - 4, y1 - 103, 2.0, TA.MIDDLE_RIGHT, "PLYN")
    bl, br = gx - 26, gx + 26
    P.line((bl, yy["T"]), (br, yy["T"]), "PLYN", 50)
    P.circle((gx, yy["T"]), 0.9, "PLYN")
    P.line((bl, yy["T"]), (bl, yy["SP"] + 6), "PLYN", 50)
    P.line((br, yy["T"]), (br, y1 - 167), "PLYN", 50)
    P.block("KK", bl, yy["KK"], "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.block("FLEX", bl, yy["FLX"], "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.block("SPORAK", bl, yy["SP"], "SANITA", s=1 / 33, rot=0)
    P.text("KK", bl - 6, yy["KK"], 1.9, TA.MIDDLE_RIGHT)
    P.text("flexi", bl - 6, yy["FLX"], 1.9, TA.MIDDLE_RIGHT)
    P.text("plynový vařič", bl, yy["SP"] - 11, 2.1, TA.MIDDLE_CENTER)
    P.text("DN 15", bl + 3, (yy["T"] + yy["KK"]) / 2, 2.0, TA.MIDDLE_LEFT, "PLYN")
    P.block("KK", br, yy["KK"], "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.text("KK", br + 5, yy["KK"], 1.9)
    P.block("KOTEL", br, y1 - 170, "ARMATURY", s=1 / 33, rot=0)
    P.text("kondenzační kotel", br, y1 - 185, 2.1, TA.MIDDLE_CENTER)
    P.text("odkouření 60/100 skrz zeď", br, y1 - 189, 1.9, TA.MIDDLE_CENTER)
    P.text("DN 15", br - 3, (yy["T"] + yy["KK"]) / 2, 2.0, TA.MIDDLE_RIGHT, "PLYN")
    # ---------- TOPENÍ
    hx = x0 + 218
    P.text("TOPENÍ", x0 + 150, y1 - 13, 3.0)
    ky = y0 + 22
    P.block("KOTEL", hx, ky, "ARMATURY", s=1 / 33)
    sup, ret = hx - 6, hx + 6
    rz_y = y0 + 112
    P.line((sup, ky + 9), (sup, rz_y), "TOPENI_PRIVOD", 35)
    P.line((ret, ky + 9), (ret, rz_y), "TOPENI_ZPATECKA", 35)
    rows = ((ky + 20, "KK", "KK", "kulové kohouty"), (ky + 36, "CERP", "FILTR", "čerpadlo / filtr"),
            (ky + 52, "PV", "VYP", "pojistný ventil / vypouštění"), (ky + 68, "ODV", "KK", "odvzdušnění / kohout"))
    for yv, nmS, nmR, lab in rows:
        P.block(nmS, sup, yv, "ARMATURY", s=1 / 14, rot=90 if nmS == "KK" else 0)
        P.block(nmR, ret, yv, "ARMATURY", s=1 / 14, rot=90 if nmR == "KK" else 0)
        P.text(lab, ret + 8, yv, 1.9)
    P.line((sup, ky + 44), (sup - 16, ky + 44), "TOPENI_PRIVOD", 35)
    P.block("EN", sup - 22, ky + 44, "ARMATURY", s=1 / 33)
    P.text("expanzní nádoba", sup - 22, ky + 55, 1.9, TA.MIDDLE_CENTER)
    P.block("ROZD", hx, rz_y + 1, "ARMATURY", s=1 / 14, sx=1.5)
    P.text("rozdělovač / sběrač", hx, rz_y - 7, 2.1, TA.MIDDLE_CENTER)
    P.text("kotel + zdroj tepla", hx + 22, ky, 2.1, TA.MIDDLE_LEFT)
    circuits = [(hx - 42, ["okruh A", "kuchyň, jídelna,", "obývací pokoj", "4 radiátory"]),
                (hx, ["okruh C", "hala, ložnice 4,", "koupelna 1", "3 radiátory"]),
                (hx + 42, ["stoupačka S1", "do 2.NP (dětské", "pokoje, ložnice,", f"koupelna 2): {rad_counts.get(2, 7)} rad."])]
    top = y0 + 150
    for cx, txt in circuits:
        P.line((cx - 2.0, rz_y + 3), (cx - 2.0, top), "TOPENI_PRIVOD", 35)
        P.line((cx + 2.0, rz_y + 3), (cx + 2.0, top), "TOPENI_ZPATECKA", 35)
        P.block("KK", cx - 2.0, rz_y + 10, "ARMATURY", s=1 / 20, rot=90)
        P.block("KK", cx + 2.0, rz_y + 10, "ARMATURY", s=1 / 20, rot=90)
        P.block("RAD", cx, top + 4, "RADIATORY", s=1 / 20, sx=0.5, rot=0)
        P.block("TRV", cx - 2.0, top - 5, "ARMATURY", s=1 / 20, rot=90)
        P.block("REG", cx + 2.0, top - 5, "ARMATURY", s=1 / 20, rot=90)
        for i, t in enumerate(txt):
            P.text(t, cx, top + 12 + (len(txt) - 1 - i) * 4.2, 2.0 if i else 2.3, TA.MIDDLE_CENTER)
    P.text("každý radiátor: TRV s termostatickou hlavicí, regulační šroubení, odvzdušnění", x0 + 148, y0 + 8, 1.9)
    P.text("dvoutrubková soustava: přívod červeně, zpátečka modře", x0 + 148, y0 + 4, 1.9)
    P.text("Rozvody plynu a topení vč. tlakových zkoušek a revizí zajišťuje oprávněná osoba.", x0 + 3, y0 + 4, 1.9)


# ---------------------------------------------------------------- hlavní sestavení
def main():
    doc = new_doc()
    make_blocks(doc)
    msp = doc.modelspace()

    sh1 = Sheet(doc, msp, 0, 0)
    sh2 = Sheet(doc, msp, 20000, 0)
    shs = Sheet(doc, msp, 0, -30000)
    floor1(sh1)
    floor2(sh2)
    section(shs)
    data1 = [(rid, name, room_poly((rid, name, rect, thk), 1).area, mat) for rid, name, rect, thk, mat, pos in ROOMS_1]
    data2 = [(rid, name, room_poly((rid, name, rect, thk), 2).area, mat) for rid, name, rect, thk, mat, pos in ROOMS_2]

    # nadpisy výkresů v modelu

    counts = count_inserts(msp)

    # ---- list A1
    lay = doc.layouts.new("A1_Pudorysy")
    lay.page_setup(size=(841, 594), margins=(0, 0, 0, 0), units="mm")
    P = Paper(lay)
    P.rect(5, 5, 836, 589, "RAMECEK", 50)
    P.rect(10, 10, 831, 584, "RAMECEK", 70)
    vp_specs = [((180, 434.5), (330, 285), (6250, 4400), 14250, "1.NP"),
                ((480, 434.5), (270, 285), (24750, 4400), 14250, "2.NP"),
                ((160, 142.5), (290, 245), (5500, 3300 - 30000), 12250, "A-A")]
    for c, sz, vc, vh, nm in vp_specs:
        vp = lay.add_viewport(center=c, size=sz, view_center_point=vc, view_height=vh,
                              dxfattribs={"layer": "VPORT"})
        vp.dxf.status = 1
        P.rect(c[0] - sz[0] / 2, c[1] - sz[1] / 2, c[0] + sz[0] / 2, c[1] + sz[1] / 2, "RAMECEK", 25)
    P.text("1.NP – PŮDORYS 1. NADZEMNÍHO PODLAŽÍ     M 1:50", 18, 286.5 + 0, 3.6, TA.MIDDLE_LEFT)
    P.text("2.NP – PŮDORYS 2. NADZEMNÍHO PODLAŽÍ     M 1:50", 348, 286.5, 3.6, TA.MIDDLE_LEFT)
    P.text("ŘEZ A–A skrz kotel a technickou místnost (pohled k jihu)     M 1:50", 18, 268.5, 3.6, TA.MIDDLE_LEFT)

    schema(P, 305, 20, 615, 265, RAD_COUNT)
    rx, rw = 625, 206
    y = rooms_table(P, rx, 577, rw, data1, data2)
    y = armatury_table(P, rx, y, rw, counts)
    y = notes_block(P, rx, y - 3)
    title_block(P, rx, 14, rx + rw, 74)

    doc.layouts.delete("Layout1")
    doc.audit()
    out = os.path.join(OUT, "dum_rodinny.dxf")
    doc.saveas(out)
    print("uloženo", out)
    print("radiátory:", RAD_COUNT)
    print("1.NP", [(r, round(a, 1)) for r, n, a, m in data1])
    print("2.NP", [(r, round(a, 1)) for r, n, a, m in data2])
    for (b, l), n in sorted(counts.items()):
        print(f"{b:9s}{l:16s}{n}")
    return doc



if __name__ == "__main__":
    main()
