"""Rysunek kontrolny czujnika długości frezu (docs/16 rozdz. 3).

Bez CadQuery: wymiary z geometria.py, DXF wspornika do kontroli i arkusz z widokiem bocznym.
Uruchom: python cad/czujnik_dlugosci.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import geometria as G  # noqa: E402

ezdxf.options.write_fixed_meta_data_for_testing = True

DXF = ROOT / "cad" / "dxf" / "czujnik_dlugosci_wspornik.dxf"
PNG = ROOT / "docs" / "img" / "czujnik_dlugosci.png"


def wymiary():
    """Liczby arkusza [mm], wszystkie z geometria.py / parametry.py."""
    polka, szer, pion, t = G.czujnik_wspornik()
    return {
        "polka": polka, "szerokosc": szer, "pion": pion, "blacha": t,
        "korpus_srednica": 2 * G.CZUJNIK_DL_R, "korpus_R": G.CZUJNIK_DL_R,
        "wysokosc": G.CZUJNIK_DL_H, "kapturek": G.CZUJNIK_KAPTUREK_H,
        "tloczek": 2 * G.CZUJNIK_TLOCZEK_R, "tuleja": 2 * G.CZUJNIK_TULEJA_R,
        "skok": G.CZUJNIK_SKOK, "wsp_z": G.CZUJNIK_DL_WSP_Z,
        "otwor_mocowania": G.WSP_OTW_D, "otwor_osi": 10.0,
    }


def dxf_wspornika(sciezka: Path | None = None) -> Path:
    """Dwa rzuty 1:1. Różne grubości ramion wykluczają proste rozwinięcie blachy."""
    w = wymiary()
    L, H, T = w["polka"], w["pion"], w["blacha"]
    doc = ezdxf.new("R2010", setup=False)
    doc.units = ezdxf.units.MM
    for layer in ("OBRYS", "OTWORY", "OPIS"):
        doc.layers.add(layer)
    msp = doc.modelspace()
    h = w["wsp_z"][1] - w["wsp_z"][0]
    msp.add_lwpolyline([(0, 0), (L, 0), (L, h), (T, h), (T, H), (0, H)], close=True,
                       dxfattribs={"layer": "OBRYS"})
    x = L + 20
    msp.add_lwpolyline([(x, 0), (x + 20, 0), (x + 20, H), (x, H)], close=True,
                       dxfattribs={"layer": "OBRYS"})
    for dy in (-6.0, 6.0):
        msp.add_circle((x + 10 + dy, G.WSP_OTW_Z - w["wsp_z"][0]), w["otwor_mocowania"] / 2,
                       dxfattribs={"layer": "OTWORY"})
    msp.add_text("S2  1:1 mm   RZUTY KONTROLNE / NIE ROZWINIECIE", dxfattribs={"height": 2, "layer": "OPIS"}).set_placement((0, H + 6))
    msp.add_text("2x D3.4   M3   rozstaw 12   gniazdo korpusu do potwierdzenia", dxfattribs={"height": 2, "layer": "OPIS"}).set_placement((0, -6))
    sciezka = sciezka or DXF
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(sciezka)
    return sciezka


def arkusz(sciezka: Path | None = None) -> Path:
    """Widok boczny z wymiarami (do warsztatu; DXF zawiera dwa rzuty)."""
    w = wymiary()
    fig, ax = plt.subplots(figsize=(9.2, 4.2))
    z0, z1 = w["wsp_z"]
    # półka i pion
    ax.add_patch(plt.Rectangle((0, z0), w["polka"], z1 - z0, fill=False, lw=1.2))
    ax.add_patch(plt.Rectangle((0, z0), w["blacha"], w["pion"], fill=False, lw=1.2))
    # korpus na końcu półki
    xk = w["polka"] + w["korpus_R"] - 1
    ax.add_patch(plt.Rectangle((xk - w["korpus_R"], z0), w["korpus_srednica"], w["wysokosc"] - z0 - w["kapturek"],
                               fill=False, lw=1.2))
    ax.add_patch(plt.Rectangle((xk - w["korpus_R"], w["wysokosc"] - w["kapturek"]), w["korpus_srednica"], w["kapturek"],
                               fill=False, lw=1.2))
    ax.annotate("", xy=(xk, w["wysokosc"]), xytext=(xk, w["wysokosc"] - w["skok"]),
                arrowprops=dict(arrowstyle="<->", color="0.2"))
    ax.text(xk + 2, w["wysokosc"] - w["skok"] / 2, f"skok {w['skok']:g}", fontsize=8)
    ax.set_xlim(-w["blacha"] - 8, w["polka"] + 2 * w["korpus_R"] + 12)
    ax.set_ylim(-1, z0 + w["pion"] + 6)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("od szyny Y  →  [mm]")
    ax.set_ylabel("Z nad posadzką [mm]")
    ax.set_title("Czujnik długości frezu – widok boczny (geometria.py)\n"
                 f"korpus Ø{w['korpus_srednica']:g}, tłoczek Ø{w['tloczek']:g} h6, tulejka Ø{w['tuleja']:g}, "
                 f"blacha {w['blacha']:g} mm, wierzch {w['wysokosc']:g} mm")
    ax.grid(True, lw=0.3)
    fig.subplots_adjust(left=0.12, right=0.98, top=0.82, bottom=0.16)
    sciezka = sciezka or PNG
    sciezka.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(sciezka, dpi=120)
    plt.close(fig)
    return sciezka


def main():
    print(dxf_wspornika())
    print(arkusz())
    w = wymiary()
    print(f"rzut pionu {w['pion']:.1f} × {w['szerokosc']:.0f} mm, półka {w['polka']:.1f}, "
          f"pion {w['pion']:.1f}")


if __name__ == "__main__":
    main()
