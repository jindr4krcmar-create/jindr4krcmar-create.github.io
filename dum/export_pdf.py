#!/usr/bin/env python3
"""Export listu A1 z dum_rodinny.dxf do PDF (skutečná velikost 841x594 mm) a PNG náhledu."""
import os, sys
import ezdxf, matplotlib
matplotlib.use("Agg")
from ezdxf.enums import TextEntityAlignment
from ezdxf.addons.drawing import matplotlib as mplb
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy

here = os.path.dirname(os.path.abspath(__file__))
doc = ezdxf.readfile(os.path.join(here, "dum_rodinny.dxf"))
lay = doc.layouts.get("A1_Pudorysy")


def fix_linetypes():
    """Jen pro export: vykreslovač ezdxf neumí text v typu čáry, zarovnání čárek ani PSLTSCALE=0 (vzorek ve výřezu zvětší 50x)."""
    doc.header["$LTSCALE"] = 1
    for space, k in ((doc.modelspace(), 50), (lay, 1)):
        for e in list(space):
            e.dxf.ltscale = e.dxf.ltscale * 50 if k == 1 and e.dxf.hasattr("ltscale") else 1 / k
            if e.dxf.layer not in ("TOPENI_ZPATECKA", "PLYN") or e.dxftype() not in ("LINE", "LWPOLYLINE") or getattr(e, "closed", False):
                continue
            lt = e.dxf.linetype if e.dxf.linetype != "BYLAYER" else doc.layers.get(e.dxf.layer).dxf.linetype
            pts = [e.dxf.start, e.dxf.end] if e.dxftype() == "LINE" else list(e.vertices_in_wcs())
            at = {n: e.dxf.get(n) for n in ("layer", "linetype", "lineweight", "ltscale") if e.dxf.hasattr(n)}
            if lt == "DASHED_MM":                       # čárka na každém konci: kreslit z obou konců ke středu
                for a, b in zip(pts, pts[1:]):
                    space.add_line(a, a.lerp(b), dxfattribs=at); space.add_line(b, a.lerp(b), dxfattribs=at)
                space.delete_entity(e)
            elif lt in GAS:
                txt, gap = GAS[lt]
                for a, b in zip(pts, pts[1:]):
                    n = int(a.distance(b) / k / (gap + 8))      # počet nápisů na úseku
                    cuts = [((i + 0.5) / n) for i in range(n)]
                    h = gap / 2 * k / a.distance(b)
                    ends = [0] + [t for c in cuts for t in (c - h, c + h)] + [1]
                    for s, t in zip(ends[::2], ends[1::2]):
                        space.add_line(a.lerp(b, s), a.lerp(b, t), dxfattribs={**at, "linetype": "CONTINUOUS"})
                    for c in cuts:
                        rot = ((b - a).angle_deg + 89.9) % 180 - 89.9
                        space.add_text(txt, height=2 * k, dxfattribs={"layer": "PLYN", "style": "ARIAL", "rotation": rot}
                                       ).set_placement(a.lerp(b, c), align=TextEntityAlignment.MIDDLE_CENTER)
                space.delete_entity(e)


GAS = {"GAS_LINE": ("GAS", 7.5), "GAS_PE_LINE": ("GAS PE", 12)}
fix_linetypes()
cfg = Configuration(background_policy=BackgroundPolicy.WHITE, lineweight_scaling=1.0)
size = (841 / 25.4, 594 / 25.4)
mplb.qsave(lay, os.path.join(here, "dum_rodinny_A1.pdf"), size_inches=size, config=cfg, bg="#ffffff")
mplb.qsave(lay, os.path.join(here, "dum_rodinny_A1_nahled.png"), dpi=110, size_inches=size, config=cfg, bg="#ffffff")
print("PDF + PNG uloženy")
