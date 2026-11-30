#!/usr/bin/env python3
"""Export listu A1 z dum_rodinny.dxf do PDF (skutečná velikost 841x594 mm) a PNG náhledu."""
import os, sys
import ezdxf, matplotlib
matplotlib.use("Agg")
from ezdxf.addons.drawing import matplotlib as mplb
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy

here = os.path.dirname(os.path.abspath(__file__))
doc = ezdxf.readfile(os.path.join(here, "dum_rodinny.dxf"))
lay = doc.layouts.get("A1_Pudorysy")
cfg = Configuration(background_policy=BackgroundPolicy.WHITE, lineweight_scaling=1.0)
size = (841 / 25.4, 594 / 25.4)
mplb.qsave(lay, os.path.join(here, "dum_rodinny_A1.pdf"), size_inches=size, config=cfg, bg="#ffffff")
mplb.qsave(lay, os.path.join(here, "dum_rodinny_A1_nahled.png"), dpi=110, size_inches=size, config=cfg, bg="#ffffff")
print("PDF + PNG uloženy")
