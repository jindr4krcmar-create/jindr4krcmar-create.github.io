# Rodinný dům – zjednodušený stavební výkres (studie)

Generované výkresy: 2 NP, bez podsklepení, 4 ložnice, 2 koupelny, plyn + topení.

| Soubor | Obsah |
|---|---|
| `dum_rodinny.dxf` | Výkres pro AutoCAD (DXF R2010, jednotky mm). Model 1:1 + list `A1_Pudorysy` s viewporty v měřítku **1:50**. |
| `dum_rodinny_A1.pdf` | Tisk listu A1 (841 × 594 mm), 100 %. |
| `dum_rodinny_A1_nahled.png` | Rychlý náhled. |
| `generate_dum.py`, `cadlib.py` | Generátor (Python, `ezdxf` + `shapely`). Změna rozměrů = úprava dat v `generate_dum.py` a spuštění. |
| `export_pdf.py` | Export PDF/PNG z DXF. |

Spuštění: `pip install ezdxf shapely matplotlib && python3 generate_dum.py && python3 export_pdf.py`

Vrstvy: STENY, OKNA, DVERE, SCHODY, NABYTEK, SANITA, KOTY, POPIS, MISTNOSTI, PLYN, TOPENI_PRIVOD,
TOPENI_ZPATECKA, RADIATORY, ARMATURY, ARMATURY_PLYN, REZ, OSA_REZU, LEGENDA.
Armatury jsou bloky (`INSERT`) – výpis na výkrese se počítá přímo z nich.

Předpoklady: obvodové zdivo 400 mm, nosné 250 mm, příčky 150 mm, výška podlaží 3,0 m, schodiště 18 × 167/280.
Jde o studii – statiku a TZB musí ověřit projektant, plyn navrhuje a reviduje oprávněná osoba (TPG 704 01).
