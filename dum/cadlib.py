"""Pomocná knihovna: vrstvy, bloky (symboly) a kreslicí funkce pro generátor domu.
Modelový prostor je v milimetrech (1 jednotka = 1 mm), souřadnice funkcí jsou v metrech."""
import math
import ezdxf
from ezdxf.enums import TextEntityAlignment as TA
from shapely.geometry import LineString, box, Polygon
from shapely.ops import unary_union

M = 1000.0
FONT = "ARIAL"

# (jméno, RGB, tloušťka čáry v 1/100 mm, typ čáry)
LAYERS = [
    ("STENY", (0, 0, 0), 50, "CONTINUOUS"),
    ("STENY_VYPLN", (90, 90, 90), 13, "CONTINUOUS"),
    ("OKNA", (0, 110, 160), 25, "CONTINUOUS"),
    ("DVERE", (120, 70, 0), 25, "CONTINUOUS"),
    ("SCHODY", (0, 0, 0), 25, "CONTINUOUS"),
    ("NABYTEK", (150, 150, 150), 13, "CONTINUOUS"),
    ("SANITA", (0, 130, 150), 25, "CONTINUOUS"),
    ("KOTY", (0, 0, 0), 13, "CONTINUOUS"),
    ("POPIS", (0, 0, 0), 13, "CONTINUOUS"),
    ("MISTNOSTI", (0, 0, 0), 13, "CONTINUOUS"),
    ("PLYN", (205, 140, 0), 50, "GAS_LINE"),
    ("TOPENI_PRIVOD", (220, 0, 0), 35, "CONTINUOUS"),
    ("TOPENI_ZPATECKA", (0, 70, 220), 35, "DASHED_MM"),
    ("RADIATORY", (170, 0, 110), 25, "CONTINUOUS"),
    ("ARMATURY", (0, 120, 0), 25, "CONTINUOUS"),
    ("ARMATURY_PLYN", (205, 140, 0), 25, "CONTINUOUS"),
    ("REZ", (0, 0, 0), 35, "CONTINUOUS"),
    ("REZ_VYPLN", (90, 90, 90), 13, "CONTINUOUS"),
    ("LEGENDA", (0, 0, 0), 18, "CONTINUOUS"),
    ("RAMECEK", (0, 0, 0), 35, "CONTINUOUS"),
    ("POZEMEK", (130, 70, 0), 25, "DASHDOT_MM"),
    ("VPORT", (128, 128, 128), 5, "CONTINUOUS"),
]


def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    # typy čar jsou definované v mm na papíře; LTSCALE = měřítko 1:50, PSLTSCALE=0  ->  stejně v modelu i ve výřezech
    doc.header["$LTSCALE"] = 50.0
    doc.header["$PSLTSCALE"] = 0
    doc.header["$LWDISPLAY"] = 1
    if FONT not in doc.styles:
        doc.styles.new(FONT, dxfattribs={"font": "arial.ttf"})
    if FONT not in doc.styles:
        doc.styles.new(FONT, dxfattribs={"font": "arial.ttf"})
    # plyn se značkou v čáře (—GAS—); topení: přívod plná čára, zpátečka čárkovaná; text v mm na papíře
    for nm, txt, h, gap, desc in (("GAS_LINE", "GAS", 2.0, 6.5, "Plyn ---- GAS ----"),
                                  ("GAS_PE_LINE", "GAS PE", 2.0, 11.0, "Plyn zemni PE ---- GAS PE ----"),
                                  ):
        doc.linetypes.add(nm, pattern=f'A,12,-3,["{txt}",{FONT},S={h},R=0.0,X=-0.1,Y={-h / 2}],-{gap}',
                          description=desc, length=15 + gap)
    doc.linetypes.add("DASHDOT_MM", pattern=[18, 12, -3, 0, -3], description="DASHDOT mm")
    doc.linetypes.add("DASHED_MM", pattern=[5, 3.5, -1.5], description="DASHED mm")
    for name, rgb, lw, lt in LAYERS:
        la = doc.layers.add(name)
        la.rgb = rgb
        la.dxf.lineweight = lw
        la.dxf.linetype = lt
        if name == "VPORT":
            la.dxf.plot = 0
    ds = doc.dimstyles.new("DIM50")
    ds.dxf.dimtxt = 2.5
    ds.dxf.dimscale = 50
    ds.dxf.dimtsz = 1.5      # architektonická šikmá značka
    ds.dxf.dimexo = 1.5
    ds.dxf.dimexe = 1.5
    ds.dxf.dimgap = 0.8
    ds.dxf.dimtad = 1
    ds.dxf.dimdec = 0
    ds.dxf.dimtxsty = FONT
    ds.dxf.dimclrd = 7
    ds.dxf.dimclre = 7
    ds.dxf.dimclrt = 7
    ds.dxf.dimdle = 1.0
    return doc


# ------------------------------------------------------------------ bloky
def _bowtie(b, w=55, h=40, handle=True):
    b.add_lwpolyline([(-w, h), (0, 0), (-w, -h)], close=True)
    b.add_lwpolyline([(w, h), (0, 0), (w, -h)], close=True)
    if handle:
        b.add_line((0, 0), (0, h + 35))
        b.add_line((-30, h + 35), (30, h + 35))


def make_blocks(doc):
    B = doc.blocks.new

    # --- armatury (vše na vrstvě 0 => barva dle vrstvy vložení)
    b = B("KK"); _bowtie(b)                       # kulový kohout
    b = B("TRV"); _bowtie(b, handle=False)        # radiátorový ventil s termostatickou hlavicí
    b.add_line((0, 0), (0, 45))
    b.add_lwpolyline([(-28, 45), (28, 45), (28, 115), (-28, 115)], close=True)
    b.add_line((-28, 80), (28, 80))
    b = B("REG"); _bowtie(b, handle=False)        # regulační šroubení zpátečky
    b.add_lwpolyline([(-22, 40), (22, 40), (22, 85), (-22, 85)], close=True)
    # odbočné armatury: počátek = místo napojení na potrubí, +y (VYP: -y) = ven z potrubí
    b = B("ODV"); b.add_line((0, 0), (0, 35)); b.add_circle((0, 62), 27)            # odvzdušňovací ventil
    b.add_line((0, 89), (0, 130)); b.add_line((-18, 108), (0, 130)); b.add_line((18, 108), (0, 130))
    b = B("VYP"); b.add_line((0, 0), (0, -30))                                      # vypouštěcí kohout
    b.add_lwpolyline([(-25, -30), (25, -30), (0, -65)], close=True)
    b.add_lwpolyline([(-25, -100), (25, -100), (0, -65)], close=True)
    b.add_line((0, -100), (0, -125)); b.add_line((-18, -125), (18, -125))
    b = B("PV"); b.add_line((0, 0), (0, 40))                                        # pojistný ventil (rohový, pružinový)
    b.add_lwpolyline([(-30, 40), (30, 40), (0, 90)], close=True)
    b.add_lwpolyline([(50, 60), (50, 120), (0, 90)], close=True)
    b.add_lwpolyline([(0, 90), (0, 105), (-20, 115), (20, 130), (-20, 145), (20, 160), (0, 170)])
    b = B("FILTR"); b.add_lwpolyline([(-70, -45), (70, -45), (70, 45), (-70, 45)], close=True)
    b.add_line((-70, -45), (70, 45)); b.add_circle((0, 0), 12)
    b = B("CERP"); b.add_circle((0, 0), 85)       # oběhové čerpadlo
    b.add_lwpolyline([(-40, -45), (-40, 45), (50, 0)], close=True)
    b = B("EN"); b.add_circle((0, 0), 125)        # expanzní nádoba
    b.add_arc((0, 0), 90, 200, 340); b.add_line((-125, 0), (125, 0))
    t = b.add_text("EN", height=60); t.set_placement((0, 55), align=TA.MIDDLE_CENTER)
    for nm, txt in (("ROZD", "ROZDĚLOVAČ"), ("SBER", "SBĚRAČ")):                   # samostatná tělesa, délka 800
        b = B(nm); b.add_lwpolyline([(-400, -40), (400, -40), (400, 40), (-400, 40)], close=True)
        b.add_text(txt, height=48, dxfattribs={"style": FONT}).set_placement((0, 0), align=TA.MIDDLE_CENTER)
    b = B("KOTEL")                                # nástěnný kondenzační kotel, záda ke zdi v y=0, +y = do místnosti
    b.add_lwpolyline([(-200, 0), (200, 0), (200, 300), (-200, 300)], close=True)
    b.add_circle((0, 150), 50); b.add_circle((0, 150), 30)                          # koaxiální odkouření 60/100
    b.add_lwpolyline([(-50, 0), (-50, -550), (50, -550), (50, 0)])                  # ... vodorovně skrz obvodovou zeď
    b.add_line((-30, 0), (-30, -550)); b.add_line((30, 0), (30, -550))
    b = B("PLYNOMER")                             # plynoměr
    b.add_lwpolyline([(-150, -110), (150, -110), (150, 110), (-150, 110)], close=True)
    t = b.add_text("G4", height=90); t.set_placement((0, 0), align=TA.MIDDLE_CENTER)
    b = B("REGPLYN")                              # regulátor tlaku plynu
    b.add_circle((0, 0), 90); b.add_line((-60, -60), (60, 60))
    b.add_lwpolyline([(40, 60), (60, 60), (60, 40)])
    b = B("HUP")                                  # hlavní uzávěr plynu v pilíři
    b.add_lwpolyline([(-175, -175), (175, -175), (175, 175), (-175, 175)], close=True)
    b.add_lwpolyline([(-140, -140), (140, -140), (140, 140), (-140, 140)], close=True)
    t = b.add_text("HUP", height=70); t.set_placement((0, -105), align=TA.MIDDLE_CENTER)
    _bowtie(b, 70, 50, handle=True)
    b = B("FLEX")                                 # flexi hadice ke spotřebiči
    pts = [(-180 + i * 10, 28 * math.sin(i * 0.9)) for i in range(37)]
    b.add_lwpolyline(pts)

    # --- zařizovací předměty; počátek = střed zadní hrany u zdi, +y = do místnosti
    b = B("WC")
    b.add_lwpolyline([(-190, 0), (190, 0), (190, 190), (-190, 190)], close=True)
    b.add_ellipse((0, 440), (0, 230, 0), 0.72)
    b.add_ellipse((0, 440), (0, 150, 0), 0.7)
    b = B("UMYV")
    b.add_lwpolyline([(-300, 0), (300, 0), (300, 450), (-300, 450)], close=True)
    b.add_ellipse((0, 235), (230, 0, 0), 0.72)
    b.add_circle((0, 235), 22); b.add_circle((0, 50), 25)
    b = B("PRACKA")
    b.add_lwpolyline([(-300, 0), (300, 0), (300, 600), (-300, 600)], close=True)
    b.add_circle((0, 320), 210); b.add_circle((0, 320), 150)
    b = B("SPORAK")
    b.add_lwpolyline([(-300, 0), (300, 0), (300, 600), (-300, 600)], close=True)
    for dx in (-140, 140):
        for dy in (160, 440):
            b.add_circle((dx, dy), 85); b.add_circle((dx, dy), 40)
    b.add_line((-300, 60), (300, 60))
    b = B("DREZ")
    b.add_lwpolyline([(-400, 0), (400, 0), (400, 600), (-400, 600)], close=True)
    b.add_lwpolyline([(-340, 70), (-20, 70), (-20, 520), (-340, 520)], close=True)
    b.add_lwpolyline([(40, 70), (340, 70), (340, 520), (40, 520)], close=True)
    b.add_circle((-180, 295), 22)
    b = B("LEDNICE")
    b.add_lwpolyline([(-300, 0), (300, 0), (300, 650), (-300, 650)], close=True)
    t = b.add_text("L", height=140); t.set_placement((0, 325), align=TA.MIDDLE_CENTER)
    b = B("RAD")   # deskový radiátor, délka 1000 (škálovat v X), hloubka 100
    b.add_lwpolyline([(-500, 0), (500, 0), (500, 100), (-500, 100)], close=True)
    b.add_line((-500, 55), (500, 55))
    b = B("RAD_Z")  # žebříkový radiátor
    b.add_lwpolyline([(-500, 0), (500, 0), (500, 100), (-500, 100)], close=True)
    for i in range(1, 8):
        b.add_line((-500 + i * 125, 0), (-500 + i * 125, 100))
    # --- rohové sanitární předměty, počátek = levý dolní roh
    b = B("SPRCHA")
    b.add_lwpolyline([(0, 0), (900, 0), (900, 900), (0, 900)], close=True)
    b.add_line((0, 0), (900, 900)); b.add_line((0, 900), (900, 0))
    b.add_circle((450, 450), 35)
    b = B("VANA")
    b.add_lwpolyline([(0, 0), (1700, 0), (1700, 750), (0, 750)], close=True)
    b.add_lwpolyline([(80, 80), (1620, 80), (1620, 670), (80, 670)], close=True)
    b.add_circle((1500, 375), 30); b.add_circle((1500, 375), 12)

    b = B("PRECHOD")                              # přechodka PE / ocel
    b.add_lwpolyline([(-75, -75), (75, -75), (75, 75), (-75, 75)], close=True)
    b.add_line((0, -75), (0, 75))
    b = B("SEVER")
    b.add_circle((0, 0), 400)
    b.add_lwpolyline([(0, 330), (-130, -300), (0, -170), (130, -300)], close=True)
    t = b.add_text("S", height=170); t.set_placement((0, 560), align=TA.BOTTOM_CENTER)


# ------------------------------------------------------------------ kreslicí pomocníci
class Sheet:
    """Kreslení do modelového prostoru s posunem (ox, oy) v mm."""

    def __init__(self, doc, msp, ox=0.0, oy=0.0):
        self.doc, self.msp, self.ox, self.oy = doc, msp, ox, oy

    def P(self, x, y):
        return (x * M + self.ox, y * M + self.oy)

    def line(self, a, b, layer, lw=None, lt=None):
        at = {"layer": layer}
        if lw is not None: at["lineweight"] = lw
        if lt: at["linetype"] = lt
        return self.msp.add_line(self.P(*a), self.P(*b), dxfattribs=at)

    def poly(self, pts, layer, close=False, lw=None, lt=None):
        at = {"layer": layer}
        if lw is not None: at["lineweight"] = lw
        if lt: at["linetype"] = lt
        return self.msp.add_lwpolyline([self.P(*p) for p in pts], close=close, dxfattribs=at)

    def rect(self, x0, y0, x1, y1, layer, lw=None, lt=None):
        return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, True, lw, lt)

    def circle(self, c, r, layer):
        return self.msp.add_circle(self.P(*c), r * M, dxfattribs={"layer": layer})

    def arc(self, c, r, a0, a1, layer):
        return self.msp.add_arc(self.P(*c), r * M, a0, a1, dxfattribs={"layer": layer})

    def text(self, s, x, y, h, layer="POPIS", align=TA.MIDDLE_CENTER, rot=0, color=None):
        at = {"layer": layer, "style": FONT, "rotation": rot}
        t = self.msp.add_text(s, height=h, dxfattribs=at)
        t.set_placement(self.P(x, y), align=align)
        return t

    def insert(self, name, x, y, layer, rot=0, sx=1.0, sy=1.0):
        return self.msp.add_blockref(name, self.P(x, y), dxfattribs={
            "layer": layer, "rotation": rot, "xscale": sx, "yscale": sy})

    def hatch_poly(self, shp, layer="STENY_VYPLN", pattern="ANSI31", scale=35, color=8):
        polys = [shp] if shp.geom_type == "Polygon" else list(shp.geoms)
        for pg in polys:
            h = self.msp.add_hatch(color=color, dxfattribs={"layer": layer})
            h.set_pattern_fill(pattern, scale=scale)
            h.paths.add_polyline_path([self.P(*c) for c in list(pg.exterior.coords)[:-1]], is_closed=True)
            for ring in pg.interiors:
                h.paths.add_polyline_path([self.P(*c) for c in list(ring.coords)[:-1]], is_closed=True)

    def outline_poly(self, shp, layer="STENY", lw=50):
        polys = [shp] if shp.geom_type == "Polygon" else list(shp.geoms)
        for pg in polys:
            self.msp.add_lwpolyline([self.P(*c) for c in list(pg.exterior.coords)[:-1]], close=True,
                                    dxfattribs={"layer": layer, "lineweight": lw})
            for ring in pg.interiors:
                self.msp.add_lwpolyline([self.P(*c) for c in list(ring.coords)[:-1]], close=True,
                                        dxfattribs={"layer": layer, "lineweight": lw})

    def dim(self, base, p1, p2, angle=0, text="<>"):
        d = self.msp.add_linear_dim(base=self.P(*base), p1=self.P(*p1), p2=self.P(*p2), angle=angle,
                                    text=text, dimstyle="DIM50", dxfattribs={"layer": "KOTY"})
        d.render()
        return d


# --- souřadnice ve zdi: osa zdi + vzdálenost podél zdi (a) + kolmo na zeď (n)
def wp(axis, c, a, n):
    return (a, c + n) if axis == "H" else (c + n, a)


def wall_pt(wall, face, a, n):
    """Bod u vnitřního líce zdi. wall: S,N,E,W = zeď, u které stojí prvek. n = vzdálenost do místnosti."""
    return {"S": (a, face + n), "N": (a, face - n), "E": (face - n, a), "W": (face + n, a)}[wall]


WALL_ROT = {"S": 0, "N": 180, "E": 90, "W": 270}


# ------------------------------------------------------------------ potrubí se u armatur přerušuje
CUT = {"KK": (55, 4), "TRV": (55, 4), "REG": (55, 4), "CERP": (85, 85), "FILTR": (70, 4), "PLYNOMER": (150, 110),
       "REGPLYN": (90, 90), "PRECHOD": (75, 4), "FLEX": (180, 4), "ROZD": (400, 40), "SBER": (400, 40)}
PIPES = ("PLYN", "TOPENI_PRIVOD", "TOPENI_ZPATECKA")


def break_pipes(layout):
    """Vyřízne potrubí uvnitř značek armatur (čára nesmí procházet symbolem)."""
    cuts = []
    for e in layout.query("INSERT"):
        if e.dxf.name in CUT:
            w, h = CUT[e.dxf.name]
            m = e.matrix44()
            cuts.append(Polygon([tuple(m.transform(p).vec2) for p in ((-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0))]))
    cuts = unary_union(cuts)
    for e in list(layout.query("LINE LWPOLYLINE")):
        if e.dxf.layer not in PIPES or (e.dxftype() == "LWPOLYLINE" and e.closed):
            continue
        ls = LineString([tuple(e.dxf.start.vec2), tuple(e.dxf.end.vec2)] if e.dxftype() == "LINE" else [p[:2] for p in e.get_points()])
        rest = ls.difference(cuts)
        if rest.equals(ls):
            continue
        at = {k: e.dxf.get(k) for k in ("layer", "lineweight", "linetype", "ltscale", "flags") if e.dxf.hasattr(k)}
        for g in getattr(rest, "geoms", [rest]):
            if g.length > 0:
                layout.add_lwpolyline(list(g.coords), dxfattribs=at)
        layout.delete_entity(e)
