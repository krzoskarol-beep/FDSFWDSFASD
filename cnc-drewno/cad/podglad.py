"""Podgląd modelu drewna (PNG): izometria z deską i krążkiem + rzut z góry z polem 400 × 600.
python cad/podglad.py   (układ rysowania jak ../cnc-beton/cad/podglad.py)"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as M  # noqa: E402

OUT = M.ROOT / "docs" / "img"


def tris(czesc, tol=1.0):
    verts, faces = czesc.bryla.val().tessellate(tol, 0.5)
    v = [(p.x, p.y, p.z) for p in verts]
    return [[v[a], v[b], v[c]] for a, b, c in faces]


def rysuj(czesci, ax, elev, azim):
    for c in czesci:
        pc = Poly3DCollection(tris(c), facecolor=M.KOLORY[c.kolor], edgecolor="none")
        ax.add_collection3d(pc)
    ax.set_xlim(-500, 500); ax.set_ylim(-560, 560); ax.set_zlim(0, 500)
    ax.set_box_aspect((1000, 1120, 500))
    ax.view_init(elev=elev, azim=azim)
    ax.set_xlabel("X"); ax.set_ylabel("Y"); ax.set_zlabel("Z")
    ax.tick_params(labelsize=6)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    x0, y0 = M.g54_zero()
    cz = M.zloz(x0 + 200, y0 + 300, 19 + M.P.KRAZEK_H + 4) + M.material(19.0) + M.krazek(x0 + 200, y0 + 300, 19.0)
    fig = plt.figure(figsize=(10, 7), constrained_layout=True)
    ax = fig.add_subplot(111, projection="3d")
    rysuj(cz, ax, 28, -58)
    ax.set_title("Grawerka do drewna – model uproszczony (ustawianie Z krążkiem na desce 19 mm)", fontsize=10,
                 loc="left")
    fig.savefig(OUT / "model_drewno_izo.png", dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 8), constrained_layout=True)
    for c in M.zloz(x0, y0, 30.0):
        bb = c.bryla.val().BoundingBox()
        if c.grupa in ("rama", "brama"):
            ax.add_patch(plt.Rectangle((bb.xmin, bb.ymin), bb.xlen, bb.ylen, fc=M.KOLORY[c.kolor], ec="k", lw=0.3))
    ax.add_patch(plt.Rectangle((x0, y0), 400, 600, fill=False, ec="tab:green", lw=1.5, label="pole 400 × 600 (frez)"))
    xo, yo = M.MB.X_OKNO, M.MB.Y_OKNO
    ax.add_patch(plt.Rectangle((xo[0], yo[0]), xo[1] - xo[0], yo[1] - yo[0], fill=False, ec="tab:blue", ls="--",
                               lw=1, label="okno osi frezu"))
    ax.set_xlim(-420, 420); ax.set_ylim(-520, 520); ax.set_aspect("equal")
    ax.legend(loc="upper right", fontsize=7); ax.set_xlabel("X [mm]"); ax.set_ylabel("Y [mm]")
    ax.set_title("Rzut z góry: rama, stopki (6) i pole pracy", fontsize=10, loc="left")
    fig.savefig(OUT / "model_drewno_gora.png", dpi=130)
    plt.close(fig)
    print("zapisano", OUT / "model_drewno_izo.png", OUT / "model_drewno_gora.png")


if __name__ == "__main__":
    main()
