#!/usr/bin/env python3
"""Generátor výkresové dokumentace: rodinný dům, 2 NP, bez podsklepení.
Výstup: dum_rodinny.dxf (model 1:1 v mm + list A1 s viewporty v měřítku 1:50).
Spuštění: python3 generate_dum.py"""
import math
import os
import ezdxf
from ezdxf import bbox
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
    ("1.04", "Technická místnost (kotel)", (7.4, 10.8, 2.6, 4.8), (N, E, P, N), "keramická dlažba", (9.51, 3.85)),
    ("1.05", "Obývací pokoj", (0.2, 5.4, 4.8, 9.8), (E, N, N, E), "dřevěná podlaha", (3.95, 6.45)),
    ("1.06", "Kuchyň s jídelnou", (5.4, 10.8, 4.8, 9.8), (N, E, N, E), "keramická dlažba", (9.1, 7.75)),
]
ROOMS_2 = [
    ("2.01", "Chodba a schodiště", (3.8, 7.4, 0.2, 4.8), (P, N, E, N), "dřevěná podlaha", (6.65, 2.3)),
    ("2.02", "Dětský pokoj 1", (0.2, 3.8, 0.2, 4.8), (E, P, E, N), "dřevěná podlaha", (2.0, 2.1)),
    ("2.03", "Koupelna 2 s WC", (7.4, 10.8, 0.2, 2.6), (N, E, E, P), "keramická dlažba", (9.22, 1.2)),
    ("2.04", "Šatna", (7.4, 10.8, 2.6, 4.8), (N, E, P, N), "dřevěná podlaha", (9.1, 3.7)),
    ("2.05", "Dětský pokoj 2", (7.4, 10.8, 4.8, 9.8), (P, E, N, E), "dřevěná podlaha", (9.1, 7.3)),
    ("2.06", "Ložnice rodičů", (0.2, 5.4, 4.8, 9.8), (E, N, N, E), "dřevěná podlaha", (4.05, 7.0)),
    ("2.07", "Chodba", (5.4, 7.4, 4.8, 9.8), (N, P, N, E), "dřevěná podlaha", (6.4, 7.5)),
]
LABEL_SHORT = {"2.03": "Koupelna 2", "1.01": "Hala", "1.04": "Tech. místnost", "1.02": "Ložnice 4", "2.01": "Chodba", "1.06": "Kuchyň + jídelna"}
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
        sh.text(f"{RISERS} x {RISE*1000:.0f}/{TREAD*1000:.0f}", 5.0, y0 + 0.62, 75, "POPIS", rot=90)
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


def draw_pair(sh, points, d=D, last=None, free="end", tee=None):
    """Přívod+zpátečka. last=(stěna, líc, pozice, délka) posledního radiátoru: každá trubka se zkrátí a končí přesně
    u své přípojky; free = volný konec trasy (end/start). tee=(přívod, zpátečka) hlavní trasy: opačný konec se
    natáhne přesně na stejnojmennou trubku, takže přívod je napojen na přívod a zpátečka na zpátečku."""
    ls = LineString(points)
    out = []
    for i, (sgn, lay) in enumerate(((+1, "TOPENI_PRIVOD"), (-1, "TOPENI_ZPATECKA"))):
        g = ls.offset_curve(sgn * d, join_style=2)
        c = list(g.coords)
        if Point(c[0]).distance(Point(points[0])) > Point(c[-1]).distance(Point(points[0])):
            c.reverse()                                                 # směr jako u trasy
        if tee:
            a, b = (0, 1) if free == "end" else (-1, -2)
            (x, y), (x1, y1) = c[a], c[b]
            k = 0.3 / math.hypot(x - x1, y - y1)
            hit = LineString([(x + (x - x1) * k, y + (y - y1) * k), (x1, y1)]).intersection(tee[i])
            assert not hit.is_empty, ("větev nedosáhne na hlavní trasu", points)
            c[a] = nearest_points(hit, Point(x, y))[0].coords[0]
        g = LineString(c)
        out.append(g)
        if last:
            wall, face, pos, length = last
            m = Point(wall_pt(wall, face, pos + (-1 if i == 0 else 1) * (length / 2 + 0.1), 0.05))
            g = substring(g, 0, g.project(m)) if free == "end" else substring(g, g.project(m), g.length)
            if g.length < 0.02:                                         # přípojka leží už na hlavní trase
                continue
        sh.poly(list(g.coords), lay, False)
    return out


RX = 7.85                                   # svislá trasa S1 u stěny x = 7,4
YS, YR = 2.84, 3.02                         # osa rozdělovače (přívod) a sběrače (zpátečka) v půdorysu
S1 = ((RX + D, YS), (RX - D, YR))           # stoupačka S1: přívod, zpátečka
MANIF = (LineString([(8.15, YS), (8.95, YS)]), LineString([(8.15, YR), (8.95, YR)]))


def riser_sym(sh, up, r=0.035, ln=0.13):
    """Kolečko + šipka na přívodu i zpátečce: nahoru = šipka 45° doprava nahoru, dolů = 45° doleva dolů."""
    k = (1 if up else -1) * math.sqrt(0.5)
    for (x, y), lay in zip(S1, ("TOPENI_PRIVOD", "TOPENI_ZPATECKA")):
        sh.circle((x, y), r, lay).dxf.linetype = "CONTINUOUS"
        b = (x + k * (r + ln), y + k * (r + ln))
        sh.poly([(x + k * r, y + k * r), b], lay, False, None, "CONTINUOUS")
        h = (b[0] - k * 0.06, b[1] - k * 0.06)
        sh.poly([b, (h[0] - k * 0.025, h[1] + k * 0.025), (h[0] + k * 0.025, h[1] - k * 0.025)], lay, True, None, "CONTINUOUS")


def kk_pair(sh, points, dist, scale=0.7, d=D):
    """Dvojice kulových kohoutů na přívodu a zpátečce, ovládání vždy ven z dvojice (nepřekrývají se)."""
    for wh, turn in (("S", 0), ("R", 180)):
        pt, ang = on_pair(points, dist, wh, d)
        valve(sh, "KK", pt, ang + turn, scale=scale)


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
            x, y, rot = pos + dx, face + 0.43 - i * 0.105, 0
        elif wall == "N":
            x, y, rot = pos + dx, face - 0.55 - i * 0.105, 0
        else:                                   # W: u ložnice/obýváku mezi OT a stoupačkou, u koupelen za potrubím
            x, y, rot = face + (0.17 if face < 1 else 0.47) + i * 0.105, pos + dx, 90
        sh.text(t, x, y, 70, "RADIATORY", TA.MIDDLE_CENTER, rot)




def radiator(sh, wall, face, pos, length, supply, ret, kind="RAD", room="", ldx=0.0):
    """Radiátor u zdi + napojení: přívod na menším konci (TRV), zpátečka na větším (REG), odvzdušnění."""
    sh.insert(kind, *wall_pt(wall, face, pos, 0), "RADIATORY", rot=WALL_ROT[wall], sx=length, sy=1)
    a0, a1 = pos - length / 2, pos + length / 2
    vrot = {"TRV": 90, "REG": 270} if wall in ("S", "N") else {"TRV": 180, "REG": 0}
    for a, which, line, vname in ((a0 - 0.1, "S", supply, "TRV"), (a1 + 0.1, "R", ret, "REG")):
        m = wall_pt(wall, face, a, 0.05)
        npt = nearest_points(line, Point(m))[0]
        end = wall_pt(wall, face, a0 if which == "S" else a1, 0.05)
        lay = "TOPENI_PRIVOD" if which == "S" else "TOPENI_ZPATECKA"
        sh.poly([(npt.x, npt.y), m, end], lay, False)
        valve(sh, vname, wall_pt(wall, face, a, 0.20), vrot[vname])
    valve(sh, "ODV", wall_pt(wall, face, a0 + 0.05, 0.10), WALL_ROT[wall], scale=0.4)
    RADS.append((len(RADS) + 1, room, round(length * 1000)))
    rad_label(sh, wall, face, pos, length, len(RADS), ldx)


def gas_pipe(sh, pts, lt=None):
    sh.poly(pts, "PLYN", False, None, lt).dxf.flags = 128      # typ čáry plynule přes lomy (GAS se vejde i na kratší úseky)


def label(sh, s, x, y, h=90, rot=0, layer="POPIS", align=TA.MIDDLE_CENTER):
    sh.text(s, x, y, h, layer, align, rot)


# ---------------------------------------------------------------- technická místnost (společné pro půdorys 1.NP a řez A–A)
XK = {"S": 10.45, "R": 10.36}                                                       # vývody topení z kotle
XA = {"PV": 10.12, "EN": 9.93, "KK1": 9.70, "CERP": 9.48, "KK2": 9.26}              # armatury na trase kotel – rozdělovač
XO = {"A": 8.80, "B": 8.55, "C": 8.30}                                              # odbočky okruhů
YG = 3.22                                                                           # osa plynu pod kotlem
XG = {"PRECHOD": 11.72, "KK": 11.25, "KOTEL": 10.54, "SPORAK": 10.28}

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
    table_chairs(sh, 5.95, 7.2, 7.75, 8.1, nx=3)
    C = TA.MIDDLE_CENTER; R = TA.MIDDLE_RIGHT
    callout(sh, "DREZ", 9.9, 6.55, R)
    callout(sh, "SPORAK", 9.1, 6.0, C)
    callout(sh, "LEDNICE", 7.55, 6.2, C)
    callout(sh, "KOTEL", 11.08, 5.14, lead=[(10.5, 3.5), (11.12, 4.88)])
    callout(sh, "SPRCHA", 11.3, 2.45, lead=[(10.5, 2.35), (11.25, 2.35)])
    callout(sh, "WC", 8.3, 1.62, lead=[(8.85, 2.0), (8.55, 1.68)])
    callout(sh, "UMYV", 8.9, -0.25, C, lead=[(8.9, 0.5), (8.9, -0.17)])
    callout(sh, "PRACKA", 10.2, -0.25, C, lead=[(10.2, 0.5), (10.2, -0.17)])

    # === TECHNICKÁ MÍSTNOST: stejné souřadnice používá řez A–A (u = 11 − x)
    boiler_y = 3.35
    sh.insert("KOTEL", *wall_pt("E", 10.6, boiler_y, 0), "ARMATURY", rot=WALL_ROT["E"])
    sh.insert("ROZD", 8.55, YS, "ARMATURY"); sh.insert("SBER", 8.55, YR, "ARMATURY")
    sh.poly([(XK["S"], 3.15), (XK["S"], YS), (8.95, YS)], "TOPENI_PRIVOD")
    sh.poly([(XK["R"], 3.15), (XK["R"], YR), (8.95, YR)], "TOPENI_ZPATECKA")
    # mezi kotlem a pojistným ventilem / expanzní nádobou nesmí být uzávěr
    for nm, x, y, rot in (("PV", XA["PV"], YS, 180), ("KK", XA["KK1"], YS, 180), ("CERP", XA["CERP"], YS, 180), ("KK", XA["KK2"], YS, 180),
                          ("VYP", XA["PV"], YR, 180), ("KK", XA["KK1"], YR, 0), ("FILTR", XA["CERP"], YR, 0), ("KK", XA["KK2"], YR, 0)):
        sh.insert(nm, x, y, "ARMATURY", rot=rot, sx=0.8 if nm == "PV" else 1, sy=0.8 if nm == "PV" else 1)
    sh.insert("ODV", 8.88, YS - 0.04, "ARMATURY", rot=180, sx=0.8, sy=0.8)
    sh.line((XA["EN"], YR), (XA["EN"], YR + 0.14), "TOPENI_ZPATECKA", None, "CONTINUOUS")
    sh.insert("EN", XA["EN"], YR + 0.265, "ARMATURY")

    # === TOPENÍ: okruhy z rozdělovače (PEX v podlaze); A = kuchyň + obývák, B = hala + ložnice 4, C = koupelna 1
    A = [(XO["A"], 2.93), (XO["A"], 4.2), (8.02, 4.2), (8.02, 9.2), (9.9, 9.2)]
    A2 = [(6.8, 9.2), (8.02, 9.2)]
    A3 = [(8.02, 5.70), (1.0, 5.70), (1.0, 9.2), (2.9, 9.2)]
    B = [(XO["B"], 2.93), (XO["B"], 3.2), (7.15, 3.2), (7.15, 0.95), (1.1, 0.95)]
    C = [(XO["C"], 2.93), (XO["C"], 2.405), (RX, 2.405), (RX, 1.6)]
    pA = draw_pair(sh, A, last=("N", 9.6, 9.2, 0.8), tee=MANIF)
    pA2 = draw_pair(sh, A2, last=("N", 9.6, 7.5, 1.0), free="start", tee=pA)
    pA3 = draw_pair(sh, A3, last=("N", 9.6, 1.9, 1.0), tee=pA)
    pB = draw_pair(sh, B, last=("S", 0.4, 1.9, 1.2), tee=MANIF)
    pC = draw_pair(sh, C, last=("W", 7.525, 2.05, 0.6), tee=MANIF)
    radiator(sh, "N", 9.6, 9.2, 0.8, *pA, room="1.06")
    radiator(sh, "N", 9.6, 7.5, 1.0, pA2[0], pA[1], room="1.06")
    radiator(sh, "N", 9.6, 1.9, 1.0, *pA3, room="1.05")
    radiator(sh, "W", 0.4, 6.9, 1.0, *pA3, room="1.05")
    radiator(sh, "S", 0.4, 5.9, 0.8, *pB, room="1.01")
    radiator(sh, "S", 0.4, 1.9, 1.2, *pB, room="1.02")
    radiator(sh, "W", 7.525, 2.05, 0.6, *pC, room="1.03", ldx=-0.08)
    count_rad(1, 7)
    kk_pair(sh, A, 0.42); kk_pair(sh, B, 0.27 + 0.33); kk_pair(sh, C, 0.19)
    # stoupačka S1 z konce rozdělovače / sběrače
    for (x, y), lay, rot in zip(S1, ("TOPENI_PRIVOD", "TOPENI_ZPATECKA"), (180, 0)):
        sh.line((8.15, y), (x, y), lay)
        sh.insert("KK", 8.04, y, "ARMATURY", rot=rot, sx=0.7, sy=0.7)
    riser_sym(sh, True)
    label(sh, "S1 nahoru 2.NP", 7.6, 3.42, 75, 0, "POPIS", TA.MIDDLE_LEFT)
    for t, x, y in (("A", 8.18, 4.32), ("B", 6.70, 2.9), ("C", XO["C"] + 0.12, 2.36)):
        label(sh, "okruh " + t, x, y, 60, 0, "ARMATURY", TA.MIDDLE_LEFT)
    sleeves(sh, W, (A, A2, A3, B, C))

    # === PLYN: od hranice pozemku (pilíř HUP s armaturami dle skici) přes zemní HDPE 25 ke kotli a sporáku
    PX, py = 14.0, 4.45                      # hranice pozemku, osa pilíře
    sh.line((PX, -1.5), (PX, 10.9), "POZEMEK", None)
    label(sh, "HRANICE POZEMKU", PX + 0.2, 8.4, 100, 90, "POZEMEK")
    sh.rect(PX - 1.5, py - 0.2, PX, py + 0.2, "PLYN", 35, "CONTINUOUS")          # pilíř 1500 x 400 (x 600 výška)
    label(sh, "HUP – plynový pilíř 1500×400×600", PX - 0.05, py + 0.32, 80, 0, "PLYN", TA.MIDDLE_RIGHT)
    gas_pipe(sh, [(PX + 0.45, py), (PX, py)], "GAS_PE_LINE")                       # od ulice
    gas_pipe(sh, [(PX, py), (PX - 1.5, py)], "CONTINUOUS")                          # v pilíři
    label(sh, "z ulice (STL)", PX + 0.3, 3.0, 85, 90, "PLYN")
    for x, blk, sc, txt in ((13.85, "KK", 1.0, "KK 32 (HUP)"), (13.6, "FILTR", 1.0, "filtr plynu"),
                            (13.32, "REGPLYN", 1.0, "regulátor tlaku plynu"), (12.98, "PLYNOMER", 0.8, "plynoměr G4"),
                            (12.65, "KK", 1.0, "KK 25")):
        sh.insert(blk, x, py, "ARMATURY_PLYN", rot=0, sx=sc, sy=sc)
        label(sh, txt, x, py - 0.32, 85, 90, "PLYN", TA.MIDDLE_RIGHT)
    gas_pipe(sh, [(PX - 1.5, py), (11.9, py), (11.9, YG), (XG["PRECHOD"], YG)], "GAS_PE_LINE")   # zemní HDPE 25, hl. 0,8 m
    label(sh, "HDPE 25 (hl. 0,8 m)", 11.74, 3.84, 75, 90, "PLYN")
    sh.insert("PRECHOD", XG["PRECHOD"], YG, "ARMATURY_PLYN")
    gas_pipe(sh, [(XG["PRECHOD"], YG), (XG["KOTEL"], YG)])                          # ocel DN 25 skrz zeď pod kotel
    sh.insert("KK", XG["KK"], YG, "ARMATURY_PLYN", rot=180)
    for x, t in ((XG["PRECHOD"], "PE/ocel"), (XG["KK"], "KK 25")):
        label(sh, t, x, YG - 0.13, 70, 90, "PLYN", TA.MIDDLE_RIGHT)
    for dy in (-0.05, 0.05):                                                        # chránička ve zdi
        sh.line((11.03, YG + dy), (10.57, YG + dy), "PLYN", 13, "CONTINUOUS")
    sh.circle((XG["KOTEL"], YG), 0.025, "PLYN").dxf.linetype = "CONTINUOUS"          # svisle do kotle (KK pod kotlem viz řez)
    gas_pipe(sh, [(XG["KOTEL"], YG), (XG["SPORAK"], YG), (XG["SPORAK"], 4.5), (8.6, 4.5), (8.6, 5.15), (8.70, 5.15)])
    for dx in (-0.05, 0.05):
        sh.line((8.6 + dx, 4.65), (8.6 + dx, 4.95), "PLYN", 13, "CONTINUOUS")
    sh.insert("KK", 8.6, 5.04, "ARMATURY_PLYN", rot=90)                              # uzávěr sporáku až v kuchyni, za ním flexi
    sh.insert("FLEX", 8.808, 5.15, "ARMATURY_PLYN", sx=0.6, sy=0.8)
    label(sh, "KK 15", 8.47, 5.04, 60, 0, "PLYN", TA.MIDDLE_RIGHT)
    label(sh, "ocel DN 15 ke sporáku", 9.45, 4.62, 70, 0, "PLYN")
    label(sh, "KK 15 kotle", 10.40, 3.62, 60, 90, "PLYN", TA.MIDDLE_LEFT); label(sh, "pod kotlem", 10.50, 3.62, 60, 90, "PLYN", TA.MIDDLE_LEFT)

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
    furn(sh, 7.475, 7.4, 8.075, 9.0); sh.text("skříň", 7.62, 8.2, 80, "NABYTEK", rot=90)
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
    callout(sh, "WC", 8.3, 1.75, lead=[(8.5, 1.95), (8.45, 1.84)])
    callout(sh, "VANA", 9.7, 2.26, C)
    callout(sh, "UMYV", 8.9, -0.25, C, lead=[(8.6, 0.5), (8.65, -0.17)])
    sh.poly([(9.2, 0.5), (9.15, -0.17)], "SANITA", False); sh.circle((9.2, 0.5), 0.025, "SANITA")
    callout(sh, "SPRCHA", 10.2, -0.25, C, lead=[(10.15, 0.5), (10.15, -0.17)])

    # --- topení 2.NP: stoupačka S1, větve v podlaze (uzavírají se na rozdělovači v 1.04)
    foot = (LineString([(7, YS), (8.5, YS)]), LineString([(7, YR), (8.5, YR)]))
    U2 = [(RX, 2.93), (RX, 1.6)]
    U3 = [(9.9, 9.2), (RX, 9.2), (RX, 2.93)]
    U1 = [(RX, 2.93), (7.15, 2.93), (7.15, 0.95), (1.1, 0.95)]
    U4 = [(RX, 9.2), (1.2, 9.2)]
    p2 = draw_pair(sh, U2, last=("W", 7.525, 2.05, 0.6), tee=foot)
    p3 = draw_pair(sh, U3, last=("N", 9.6, 9.2, 0.8), free="start", tee=foot)
    p1 = draw_pair(sh, U1, last=("S", 0.4, 1.9, 1.2), tee=[unary_union([a, b]) for a, b in zip(p2, p3)])
    p4 = draw_pair(sh, U4, last=("N", 9.6, 1.9, 1.0), tee=p3)
    radiator(sh, "S", 0.4, 5.9, 0.8, *p1, room="2.01")
    radiator(sh, "S", 0.4, 1.9, 1.2, *p1, room="2.02")
    radiator(sh, "W", 7.525, 2.05, 0.6, *p2, room="2.03", ldx=-0.08)
    radiator(sh, "N", 9.6, 9.2, 0.8, *p3, room="2.05")
    radiator(sh, "N", 9.6, 6.4, 0.8, *p4, room="2.07")
    radiator(sh, "N", 9.6, 3.7, 0.8, *p4, room="2.06")
    radiator(sh, "N", 9.6, 1.9, 1.0, *p4, room="2.06")
    count_rad(2, 7)
    riser_sym(sh, False)
    label(sh, "S1 dolů 1.NP", 8.0, 2.93, 75, 0, "POPIS", TA.MIDDLE_LEFT)
    sleeves(sh, W, (U1, U2, U3, U4))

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


# ---------------------------------------------------------------- řez A–A (rovina y = 3,28 m, pohled k jihu)
ZK, ZF = 1.55, 2.45                 # výšky v 1.04: spodek kotle, osa odkouření ve zdi
ZS, ZR, ZG = 1.30, 1.00, 0.45       # přívod + rozdělovač, zpátečka + sběrač, vstup plynu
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
    for xs, xe in ((-0.7, -0.2), (12.12, 12.42)):
        sh.line((xs, y), (xe, y), "KOTY", 50)
        xa = xs if xs < 0 else xe
        sh.line((xa, y), (xa, y - 0.4), "KOTY", 35)
        sh.poly([(xa, y - 0.42), (xa - 0.07, y - 0.25), (xa + 0.07, y - 0.25)], "KOTY", True, 18)
        sh.text("A", xa, y - 0.65, 160, "KOTY")


def rad_front(sh, x0, x1, zb, n, du=0.0):
    """Otopné těleso na jižní stěně (pohled zepředu) s ventilem, šroubením, odvzdušněním a popisem."""
    u0, u1 = U(x1), U(x0)
    L = round((x1 - x0) * 1000)
    sh.rect(u0, zb + 0.25, u1, zb + 0.55, "RADIATORY", 25)
    for z in (zb + 0.35, zb + 0.45):
        sh.line((u0, z), (u1, z), "RADIATORY", 9)
    sh.poly([(u1 + 0.1, zb), (u1 + 0.1, zb + 0.30), (u1, zb + 0.30)], "TOPENI_PRIVOD", False)
    sh.poly([(u0 - 0.1, zb), (u0 - 0.1, zb + 0.30), (u0, zb + 0.30)], "TOPENI_ZPATECKA", False)
    sh.insert("TRV", u1 + 0.1, zb + 0.15, "ARMATURY", rot=270)
    sh.insert("REG", u0 - 0.1, zb + 0.15, "ARMATURY", rot=90)
    sh.insert("ODV", u1, zb + 0.50, "ARMATURY", rot=270, sx=0.8, sy=0.8)
    for i, t in enumerate((f"OT{n} – {RAD_VYROBCE}", f"VK 22-{RAD_H}-{L}", f"{RAD_H}×{L}×{RAD_D}")):
        sh.text(t, (u0 + u1) / 2 + du, zb + 0.83 - i * 0.105, 70, "RADIATORY")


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
    walls = walls.difference(unary_union([box(-0.05, ZF - 0.08, 0.45, ZF + 0.08), box(-0.05, ZG - 0.05, 0.45, ZG + 0.05),  # prostupy: odkouření, plyn
                                          box(U(S1[0][0]) - 0.05, z2 - slab - 0.01, U(S1[1][0]) + 0.05, z2 + 0.01)]))    # stoupačka S1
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
    # schodiště: 1. rameno řezané ve stupni 7 (+1,167), 2. rameno ve stupni 11 (+1,833) a dál stoupá od řezu k +3,000
    cut_st = []
    for u0_, u1_, zt_ in ((U(4.95), U(3.95), 7 * RISE), (U(6.05), U(5.05), 11 * RISE)):
        f = box(u0_, zt_ - 0.32, u1_, zt_); cut_st.append(f)
        sh.hatch_poly(f, "REZ_VYPLN", "ANSI37", 30); sh.outline_poly(f, "REZ", 25)
    for k in range(11, RISERS):
        sh.rect(U(6.05), k * RISE, U(5.05), (k + 1) * RISE, "SCHODY", 13); cut_st.append(box(U(6.05), k * RISE, U(5.05), (k + 1) * RISE))
    for x in (3.95, 6.05):                                                                  # zábradlí otvoru ve 2.NP
        sh.rect(U(x) - 0.02, z2, U(x) + 0.02, z2 + 1.0, "SCHODY", 25)
    # střecha v rovině řezu
    rf = box(-0.5, zr0, 11.5, zr0 + 0.22)
    sh.hatch_poly(rf, "REZ_VYPLN", "ANSI31", 40); sh.outline_poly(rf, "REZ", 35)
    # výškové kóty
    for z, s_ in ((-0.15, "-0,150 terén"), (0.0, "±0,000"), (z2, "+3,000"), (zt, "+6,000")):
        x = 12.3 if z < 0 else 11.25
        sh.poly([(x, z), (x + 0.15, z + 0.13), (x - 0.15, z + 0.13)], "KOTY", True, 18)
        sh.line((11.0, z), (12.6, z), "KOTY", 13)
        sh.text(s_, 11.45, (z - 0.33) if z < -0.1 else (z + 0.07), 110, "KOTY", TA.BOTTOM_LEFT)
    sh.dim((0, -1.7), (0.2, -1.05), (3.6, -1.05), 0)
    sh.dim((0, -1.7), (3.6, -1.05), (7.2, -1.05), 0)
    sh.dim((0, -1.7), (7.2, -1.05), (10.8, -1.05), 0)
    sh.dim((0, -2.4), (0.0, -1.05), (11.0, -1.05), 0)
    # --- co je vidět za rovinou řezu (jižní stěna): okna, dveře, otopná tělesa
    for zb in (0.0, z2):
        win_front(sh, 1.3, 2.7, zb)
        rad_front(sh, 1.3, 2.5, zb, 6 if zb == 0 else 9)
        rad_front(sh, 5.5, 6.3, zb, 5 if zb == 0 else 8, du=-0.95)
    door = LineString([(U(5.3), 0), (U(5.3), 2.1), (U(4.3), 2.1), (U(4.3), 0)]).difference(unary_union(cut_st))
    for g in getattr(door, "geoms", [door]):
        sh.poly(list(g.coords), "DVERE", False, 25)
    sh.text("vstupní dveře", (U(5.3) + U(4.3)) / 2, 0.45, 80, "DVERE")
    win_front(sh, 4.3, 5.3, z2)
    # --- technická místnost 1.04: polohy u = 11 − x shodné s půdorysem 1.NP
    A_, G_ = "ARMATURY", "ARMATURY_PLYN"
    sh.hatch_poly(box(0.4, ZK, 0.7, ZK + 0.7), "REZ_VYPLN", "ANSI37", 25)
    sh.rect(0.4, ZK, 0.7, ZK + 0.7, A_, 50)
    zk = ZK + 0.7
    for o in (0.05, 0.03):                                                          # koaxiální odkouření 60/100: z vrchu kotle, kolenem ven
        sh.poly([(0.55 - o, zk), (0.55 - o, ZF - o), (-0.15, ZF - o), (-0.15, ZF + o), (0.55 + o, ZF + o), (0.55 + o, zk)], A_, False)
    sh.text("odkouření 60/100", -0.25, ZF, 70, "SANITA", TA.MIDDLE_RIGHT)
    callout(sh, "KOTEL", -0.2, 2.02, TA.MIDDLE_RIGHT, lead=[(0.46, 1.75), (-0.15, 1.92)],
            lines=("Kondenzační plynový kotel", "VAILLANT, do 24 kW", "400×300×700"))
    # plyn: zemní HDPE od pilíře -> přechodka -> ocel po fasádě -> uzávěr -> zeď -> svisle do kotle; odbočka ke sporáku
    ug = {k: U(v) for k, v in XG.items()}
    gas_pipe(sh, [(U(11.9), -0.95), (ug["PRECHOD"], -0.95)], "GAS_PE_LINE")
    sh.circle((U(11.9), -0.95), 0.03, "PLYN").dxf.linetype = "CONTINUOUS"
    sh.insert("PRECHOD", ug["PRECHOD"], -0.95, G_)
    gas_pipe(sh, [(ug["PRECHOD"], -0.95), (-0.5, -0.95), (-0.5, ZG), (ug["KOTEL"], ZG), (ug["KOTEL"], ZK)])
    gas_pipe(sh, [(ug["KOTEL"], ZG), (ug["SPORAK"], ZG)])
    sh.circle((ug["SPORAK"], ZG), 0.03, "PLYN").dxf.linetype = "CONTINUOUS"
    sh.insert("KK", ug["KK"], ZG, G_)
    sh.insert("KK", ug["KOTEL"], 0.80, G_, rot=270, sx=0.8, sy=0.8)
    for z in (ZG - 0.05, ZG + 0.05):
        sh.line((-0.03, z), (0.43, z), "PLYN", 13, "CONTINUOUS")
    for t, u_, z, al in (("HDPE 25 od pilíře HUP", -1.72, -1.13, TA.MIDDLE_LEFT), ("přechodka PE/ocel", -0.62, -0.78, TA.MIDDLE_RIGHT),
                         ("ocel DN 25", -0.58, 0.12, TA.MIDDLE_RIGHT), ("KK 25 – uzávěr", -0.1, 0.72, TA.MIDDLE_RIGHT),
                         ("před vstupem", -0.1, 0.62, TA.MIDDLE_RIGHT), ("KK 15", 0.54, 0.80, TA.MIDDLE_LEFT),
                         ("ke sporáku", 0.46, 0.34, TA.MIDDLE_LEFT)):
        sh.text(t, u_, z, 70, "PLYN", al)
    # topení kotel – rozdělovač / sběrač
    uR, uL = U(8.15), U(8.95)                                                       # konce rozdělovače
    sh.poly([(U(XK["S"]), ZK), (U(XK["S"]), ZS), (uL, ZS)], "TOPENI_PRIVOD")
    sh.poly([(U(XK["R"]), ZK), (U(XK["R"]), ZR), (uL, ZR)], "TOPENI_ZPATECKA")
    sh.insert("ROZD", (uL + uR) / 2, ZS, A_); sh.insert("SBER", (uL + uR) / 2, ZR, A_)
    ua = {k: U(v) for k, v in XA.items()}
    for nm, k, txt in (("PV", "PV", "poj. ventil 2,5 bar"), ("KK", "KK1", "KK DN 25"), ("CERP", "CERP", "čerpadlo DN 25"), ("KK", "KK2", "KK DN 25")):
        sh.insert(nm, ua[k], ZS, A_)
        sh.text(txt, ua[k], ZS + 0.20, 70, A_, TA.MIDDLE_LEFT, 90)
    for nm, k, txt in (("VYP", "PV", "vyp."), ("KK", "KK1", "KK DN 25"), ("FILTR", "CERP", "filtr DN 25"), ("KK", "KK2", "KK DN 25")):
        sh.insert(nm, ua[k], ZR, A_, rot=180 if nm == "KK" else 0)
        sh.text(txt, ua[k], ZR - (0.15 if nm != "FILTR" else 0.08), 70, A_, TA.MIDDLE_RIGHT, 90)
    sh.line((ua["EN"], ZR), (ua["EN"], ZR - 0.20), "TOPENI_ZPATECKA", None, "CONTINUOUS")
    sh.insert("EN", ua["EN"], ZR - 0.325, A_)
    sh.text("exp. nádoba 18 l", ua["EN"], 0.32, 70, A_, TA.MIDDLE_LEFT)
    sh.insert("ODV", U(8.88), ZS + 0.04, A_); sh.text("odvzdušnění", U(8.88), ZS + 0.20, 70, A_, TA.MIDDLE_LEFT, 90)
    for k, sg in (("A", 1), ("B", 1), ("C", -1)):                                   # okruhy dolů do podlahy (A, B k severu, C k jihu)
        us, ur = U(XO[k]) + sg * D, U(XO[k]) - sg * D
        sh.line((us, ZS), (us, 0), "TOPENI_PRIVOD"); sh.line((ur, ZR), (ur, 0), "TOPENI_ZPATECKA")
        sh.insert("KK", us, 1.15, A_, rot=-90 * sg, sx=0.7, sy=0.7); sh.insert("KK", ur, 0.85, A_, rot=90 * sg, sx=0.7, sy=0.7)
        sh.text(f"okruh {k}", U(XO[k]) + 0.115, 0.40, 70, A_, rot=90)
    for (x, _), z, lay in zip(S1, (ZS, ZR), ("TOPENI_PRIVOD", "TOPENI_ZPATECKA")):    # stoupačka S1 do podlahy 2.NP
        sh.poly([(uR, z), (U(x), z), (U(x), z2)], lay)
        sh.insert("KK", U(8.04), z, A_, sx=0.7, sy=0.7)
    sh.text("stoupačka S1 do 2.NP", U(S1[0][0]) - 0.08, 2.1, 70, A_, rot=90)
    for txt, u_, z in (("1.04 tech. místnost", 0.5, 0.16), ("1.01 hala", 4.0, 2.55),
                       ("1.02 ložnice 4", 7.6, 2.55), ("2.04 šatna", 0.5, 5.55),
                       ("2.01 chodba", 4.0, 5.55), ("2.02 dětský pokoj 1", 7.6, 5.55)):
        sh.text(txt, u_, z, 100, "POPIS", TA.MIDDLE_LEFT)
    sh.text("podkroví (neobytné, nevyužité)", 5.5, 7.0, 110, "POPIS")
    sh.text("zdivo obvodové 400, nosné 250, příčky 150 mm; základové pasy š. 600/500 mm, hloubka 1,05 m, bez podsklepení; pohled k jihu", 5.5, -2.6, 100, "POPIS")


# ---------------------------------------------------------------- list A1 (papírový prostor, mm)
class Paper:
    def __init__(self, lay):
        self.l = lay

    def line(self, a, b, layer="LEGENDA", lw=None, lt=None):
        lt = lt or ("DASHED_MM" if layer == "TOPENI_ZPATECKA" else None)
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


ARM_INFO = [  # (blok, vrstva vložení, popis, DN / poznámka)
    ("PRECHOD", "ARMATURY_PLYN", "Přechodka PE / ocel (HDPE 25 / ocel)", "DN 25"),
    ("FILTR", "ARMATURY_PLYN", "Filtr plynu v pilíři", "DN 32"),
    ("REGPLYN", "ARMATURY_PLYN", "Regulátor tlaku plynu", "DN 25"),
    ("PLYNOMER", "ARMATURY_PLYN", "Plynoměr G4", "G4"),
    ("KK", "ARMATURY_PLYN", "Kulový kohout plynu (KK 32 = HUP, KK 25, před spotřebiči)", "DN 15–32"),
    ("FLEX", "ARMATURY_PLYN", "Flexibilní plynová hadice ke sporáku", "DN 15"),
    ("SPORAK", "SANITA", "Plynový sporák (vařič) – spotřebič", "4 hořáky"),
    ("KOTEL", "ARMATURY", "Kondenzační plynový kotel (nástěnný, odkouření 60/100)", "do 24 kW"),
    ("ROZD", "ARMATURY", "Rozdělovač topení (přívod: okruhy A, B, C + stoupačka)", "DN 25"),
    ("SBER", "ARMATURY", "Sběrač topení (zpátečka)", "DN 25"),
    ("CERP", "ARMATURY", "Oběhové čerpadlo", "DN 25"),
    ("FILTR", "ARMATURY", "Filtr (lapač nečistot) na zpátečce", "DN 25"),
    ("PV", "ARMATURY", "Pojistný ventil 2,5 bar", "DN 15"),
    ("EN", "ARMATURY", "Expanzní nádoba", "18 l"),
    ("KK", "ARMATURY", "Kulový kohout topení (kotel, okruhy, stoupačka)", "DN 25 / 20"),
    ("TRV", "ARMATURY", "Radiátorový ventil s termostatickou hlavicí", "DN 15"),
    ("REG", "ARMATURY", "Regulační šroubení radiátoru (zpátečka)", "DN 15"),
    ("ODV", "ARMATURY", "Odvzdušňovací ventil (OT + rozdělovač)", "DN 8"),
    ("VYP", "ARMATURY", "Vypouštěcí kohout", "DN 15"),
    ("RAD", "RADIATORY", "Deskový radiátor AIRFEL VK 22-300-L", "typ 22"),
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
    for blk, lay, popis, dn in ARM_INFO:
        n = counts.get((blk, lay), 0)
        bb = bbox.extents(P.l.doc.blocks.get(blk))                  # značka se vejde do řádku a je vystředěná
        s = min(1 / 20, 5.0 / bb.size.y, 21.0 / bb.size.x)
        P.rect(cols[0], y - rh, cols[-1], y, lw=9)
        P.block(blk, x0 + 12 - bb.center.x * s, y - rh / 2 - bb.center.y * s, lay, s=s)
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
        "5) Plyn: přípojka z ulice na východní straně, HUP v pilíři, uzávěr před vstupem do domu, KK před kotlem i sporákem.",
        "    Potrubí a revize dle TPG 704 01 a ČSN EN 1775 – navrhuje a reviduje oprávněná osoba.",
        "6) Topení: dvoutrubkový systém, radiátory s TRV; rozvody PEX v podlaze (S1 26×3, okruhy 20×2, přípojky OT 16×2 – dle skici, ověřit výpočtem).",
        "    Pojistný ventil a expanzní nádoba jsou napojeny mezi kotlem a prvním uzávěrem (nesmí jít uzavřít).",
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
            ("Datum", "25. 12. 2026"),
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
    P.text("HUP – pilíř 1500×400×600", gx - 16, yp[0] + 3, 2.0, TA.MIDDLE_RIGHT)
    P.text("na hranici pozemku", gx - 16, yp[0] - 1, 2.0, TA.MIDDLE_RIGHT)
    for y_, blk, sc, txt in ((yp[0], "KK", 1 / 14, "KK 32 (HUP)"), (yp[1], "FILTR", 1 / 14, "filtr plynu"),
                             (yp[2], "REGPLYN", 1 / 14, "regulátor tlaku plynu"), (yp[3], "PLYNOMER", 1 / 25, "plynoměr G4"),
                             (yp[4], "KK", 1 / 14, "KK 25")):
        P.block(blk, gx, y_, "ARMATURY_PLYN", s=sc, rot=90 if blk in ("KK", "FILTR") else 0)
        P.text(txt, gx + 17, y_, 2.1)
    P.block("PRECHOD", gx, y1 - 95, "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.block("KK", gx, y1 - 105, "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.text("KK 25 před vstupem do domu", gx + 7, y1 - 105, 2.0)
    P.text("přechodka PE/ocel", gx + 7, y1 - 95, 2.0)
    P.text("HDPE 25 (zemní)", gx - 14, y1 - 91, 2.0, TA.MIDDLE_RIGHT, "PLYN")
    P.text("ocel DN 25", gx - 7, y1 - 102, 2.0, TA.MIDDLE_RIGHT, "PLYN")
    bl, br = gx - 26, gx + 26
    P.line((bl, yy["T"]), (br, yy["T"]), "PLYN", 50)
    P.circle((gx, yy["T"]), 0.9, "PLYN")
    P.line((bl, yy["T"]), (bl, yy["SP"] + 6), "PLYN", 50)
    kx, kb = br + 16, y1 - 172                                     # kotel: plyn zespodu, odkouření z vrchu ven
    P.poly([(br, yy["T"]), (br, kb - 9), (kx - 4, kb - 9), (kx - 4, kb)], "PLYN", False, 50)
    P.rect(kx - 8, kb, kx + 8, kb + 24, "ARMATURY", 35); P.text("KOTEL", kx, kb + 12, 2.4, TA.MIDDLE_CENTER, "ARMATURY")
    P.poly([(kx - 1.5, kb + 24), (kx - 1.5, kb + 31.5), (kx + 20, kb + 31.5)], "ARMATURY")
    P.poly([(kx + 1.5, kb + 24), (kx + 1.5, kb + 28.5), (kx + 20, kb + 28.5), (kx + 20, kb + 31.5)], "ARMATURY")
    P.line((kx, kb), (kx, kb - 6), "TOPENI_PRIVOD", 35); P.line((kx + 4, kb), (kx + 4, kb - 6), "TOPENI_ZPATECKA", 35)
    P.text("topení (viz vpravo)", kx + 6, kb - 5, 1.9)
    P.block("KK", bl, yy["KK"], "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.block("FLEX", bl, yy["FLX"], "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.block("SPORAK", bl, yy["SP"] - 12.5, "SANITA", s=1 / 33, rot=0)
    P.text("KK", bl - 6, yy["KK"], 1.9, TA.MIDDLE_RIGHT)
    P.text("flexi", bl - 6, yy["FLX"], 1.9, TA.MIDDLE_RIGHT)
    P.text("plynový sporák", bl, yy["SP"] - 16, 2.1, TA.MIDDLE_CENTER)
    P.text("DN 15", bl + 3, (yy["T"] + yy["KK"]) / 2, 2.0, TA.MIDDLE_LEFT, "PLYN")
    P.block("KK", br, yy["KK"], "ARMATURY_PLYN", s=1 / 14, rot=90)
    P.text("KK", br + 5, yy["KK"], 1.9)
    P.text("kondenzační kotel", kx + 4, kb - 13, 2.1, TA.MIDDLE_CENTER)
    P.text("odkouření 60/100 skrz zeď", kx + 4, kb + 35, 1.9, TA.MIDDLE_CENTER)
    P.text("DN 15", br - 3, (yy["T"] + yy["KK"]) / 2, 2.0, TA.MIDDLE_RIGHT, "PLYN")
    # ---------- TOPENÍ
    hx = x0 + 218
    P.text("TOPENÍ", x0 + 150, y1 - 13, 3.0)
    ky = y0 + 16
    P.rect(hx - 14, ky, hx + 14, ky + 14, "ARMATURY", 35); P.text("KOTEL", hx, ky + 7, 2.6, TA.MIDDLE_CENTER, "ARMATURY")
    sup, ret, zs, zr = hx - 9, hx + 9, y0 + 112, y0 + 122             # zs = rozdělovač (přívod), zr = sběrač (zpátečka)
    P.line((sup, ky + 14), (sup, zs - 2.5), "TOPENI_PRIVOD", 35)
    P.line((ret, ky + 14), (ret, zs - 2.5), "TOPENI_ZPATECKA", 35); P.line((ret, zs + 2.5), (ret, zr - 2.5), "TOPENI_ZPATECKA", 35)
    for t, y_ in (("ROZDĚLOVAČ", zs), ("SBĚRAČ", zr)):
        P.rect(hx - 65, y_ - 2.5, hx + 65, y_ + 2.5, "ARMATURY", 25); P.text(t, hx + 1, y_, 2.6, TA.MIDDLE_CENTER, "ARMATURY")
    P.block("PV", sup, ky + 24, "ARMATURY", s=1 / 14, rot=90); P.text("pojistný ventil 2,5 bar", sup - 14, ky + 24, 1.9, TA.MIDDLE_RIGHT)
    P.line((ret, ky + 24), (ret + 10, ky + 24), "TOPENI_ZPATECKA", 35)
    P.block("EN", ret + 14, ky + 24, "ARMATURY", s=1 / 30); P.text("expanzní nádoba 18 l", ret + 20, ky + 24, 1.9)
    P.block("VYP", ret, ky + 35, "ARMATURY", s=1 / 14, rot=90); P.text("vypouštění", ret + 11, ky + 35, 1.9)
    for y_, nmS, nmR, tS, tR in ((ky + 47, "KK", "KK", "KK DN 25", "KK DN 25"), (ky + 62, "CERP", "FILTR", "čerpadlo", "filtr"),
                                 (ky + 77, "KK", "KK", "KK DN 25", "KK DN 25")):
        P.block(nmS, sup, y_, "ARMATURY", s=1 / 14, rot=90); P.block(nmR, ret, y_, "ARMATURY", s=1 / 14, rot=270)
        P.text(tS, sup - 9, y_, 1.9, TA.MIDDLE_RIGHT); P.text(tR, ret + 9, y_, 1.9)
    P.block("ODV", hx - 65, zs, "ARMATURY", s=1 / 16, rot=90); P.text("odvzdušnění", hx - 65, zs - 5, 1.9, TA.MIDDLE_CENTER)
    top = y0 + 150
    for cx, txt in ((hx - 48, ["okruh A", "kuchyň, jídelna,", "obývací pokoj", "4 radiátory"]),
                    (hx - 15.5, ["okruh B", "hala, ložnice 4", "2 radiátory"]), (hx + 17.5, ["okruh C", "koupelna 1", "1 radiátor"]),
                    (hx + 50, ["stoupačka S1", "do 2.NP", f"{rad_counts.get(2, 7)} radiátorů"])):
        for dx, z_, lay, vn, rot in ((-5, zs, "TOPENI_PRIVOD", "TRV", 90), (5, zr, "TOPENI_ZPATECKA", "REG", 270)):
            if z_ == zs:                                              # přívod prochází za sběračem
                P.line((cx + dx, zs + 2.5), (cx + dx, zr - 2.5), lay, 35)
            P.line((cx + dx, zr + 2.5), (cx + dx, top + 4), lay, 35)
            P.block("KK", cx + dx, zr + 9, "ARMATURY", s=1 / 16, rot=rot)
            P.block(vn, cx + dx, top - 5, "ARMATURY", s=1 / 16, rot=rot)
        P.block("RAD", cx, top + 4, "RADIATORY", s=1 / 20, sx=0.45)
        P.block("ODV", cx + 11, top + 8, "ARMATURY", s=1 / 26, rot=270)
        for i, t in enumerate(txt):
            P.text(t, cx, top + 15 + (len(txt) - 1 - i) * 4.2, 2.0 if i else 2.3, TA.MIDDLE_CENTER)
    P.text("každý radiátor: TRV s termostatickou hlavicí, regulační šroubení, odvzdušnění", x0 + 148, y0 + 8, 1.9)
    P.text("dvoutrubková soustava: přívod červeně plně, zpátečka modře čárkovaně", x0 + 148, y0 + 4, 1.9)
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
    counts = count_inserts(msp)                          # výpis jen z půdorysů, řez kreslí tytéž kusy podruhé
    counts["KK", "ARMATURY_PLYN"] += 1                   # kohout na svislé trubce pod kotlem je vidět jen v řezu
    section(shs)
    break_pipes(msp)
    data1 = [(rid, name, room_poly((rid, name, rect, thk), 1).area, mat) for rid, name, rect, thk, mat, pos in ROOMS_1]
    data2 = [(rid, name, room_poly((rid, name, rect, thk), 2).area, mat) for rid, name, rect, thk, mat, pos in ROOMS_2]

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

    break_pipes(lay)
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
