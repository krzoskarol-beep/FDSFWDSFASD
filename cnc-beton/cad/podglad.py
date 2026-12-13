"""Podgląd modelu (PNG) do dokumentacji: widok izometryczny + rzut z góry. python cad/podglad.py"""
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
        pc = Poly3DCollection(tris(c), facecolor=M.KOLORY[c.kolor], edgecolor="none", alpha=1.0)
        pc.set_sort_zpos(None)
        ax.add_collection3d(pc)
    ax.set_xlim(-500, 500); ax.set_ylim(-560, 560); ax.set_zlim(0, 500)
    ax.set_box_aspect((1000, 1120, 500))
    ax.view_init(elev=elev, azim=azim)
    ax.set_xlabel("X"); ax.set_ylabel("Y"); ax.set_zlabel("Z")
    ax.tick_params(labelsize=6)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cz = M.zloz_g54(200, 300, 5.0, sonda=True)
    fig = plt.figure(figsize=(10, 7), constrained_layout=True)
    ax = fig.add_subplot(111, projection="3d")
    rysuj(cz, ax, 28, -58)
    ax.set_title("Grawerka do betonu – model uproszczony (sonda rozłożona, frez w środku pola)", fontsize=10,
                 loc="left")
    fig.savefig(OUT / "model_izo.png", dpi=130)
    plt.close(fig)
    print("zapisano", OUT / "model_izo.png")


if __name__ == "__main__":
    main()
