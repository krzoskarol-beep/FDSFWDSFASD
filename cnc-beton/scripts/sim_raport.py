"""Raport symulacji autolevelu -> docs/07_symulacja.md + docs/img/sym_*.png.

Uruchom: python scripts/sim_raport.py   (wynik deterministyczny – stałe ziarno szumu)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from autolevel import sim as S  # noqa: E402
from autolevel.config import Konfiguracja  # noqa: E402
from autolevel.correct import obszar_skrawania  # noqa: E402
from autolevel.przebieg import GLEBOKOSC, graweruj, kalibruj, skanuj, sonduj_punkty, weryfikuj  # noqa: E402

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"
KAL_ROG = ((60, 520), (70, 530), (80, 520))


def staty(g):
    sr = sum(g) / len(g)
    return {"n": len(g), "min": min(g), "max": max(g), "sr": sr, "rozrzut": max(g) - min(g),
            "bl": max(abs(d - GLEBOKOSC) for d in g)}


def scenariusze(cfg):
    wyn = []

    def dodaj(nazwa, g, uwagi=""):
        wyn.append((nazwa, staty(g), uwagi))

    for nazwa, pw in [("płaska", S.plaska()), ("pochylona 1 % / −0,5 %", S.nachylona())]:
        m, sm = skanuj(pw, cfg, szum_sondy=0.005)
        kal = kalibruj(m, pw, cfg)
        w = weryfikuj(m, sm, cfg)
        _, r, g = graweruj(m, kal["oz"], sm, cfg)
        dodaj(nazwa + ", siatka 100 mm", g, f"weryfikacja max|Δ| {w['max_abs_delta']:.3f} mm; Z wyj. "
              f"{r.z_out_min:.2f}…{r.z_out_max:.2f}")
    # bez korekty
    sm = S.SimMaszyna(S.nachylona())
    sm.wykonaj(S.zadanie_tekstowe(glebokosc=GLEBOKOSC))
    g0 = [d for _, _, d in S.glebokosci(sm, lambda x, y: 0.0, GLEBOKOSC)]
    pts0 = [(x, y, d) for x, y, d in S.glebokosci(sm, lambda x, y: 0.0, GLEBOKOSC)]
    dodaj("pochylona, BEZ korekty (Z0 w środku)", g0, "punkt odniesienia")
    m, sm = skanuj(S.nachylona(), cfg, szum_sondy=0.005)
    kal = kalibruj(m, S.nachylona(), cfg)
    _, _, _ = graweruj(m, kal["oz"], sm, cfg)
    pts1 = S.glebokosci(sm, lambda x, y: m.z_interp(x, y) - kal["oz"], GLEBOKOSC)
    # nierówna, garb w węźle -> potwierdzenie + zagęszczenie
    pw = S.nierowna()
    m, sm = skanuj(pw, cfg)
    z = sonduj_punkty(sm, [(200, 300)], cfg)
    m.scal_ponowny_pomiar({(200, 300): z[0]}, 0.1)
    nx, ny = m.propozycja_zageszczenia(cfg.tol_interpolacja)
    gm = m.zageszczona(nx, ny)
    brak = [(x, y) for _, _, x, y in gm.brakujace()]
    for (x, y), zz in zip(brak, sonduj_punkty(sm, brak, cfg)):
        gm.z_wyzw[gm.ys.index(y)][gm.xs.index(x)] = zz
    gm.waliduj(cfg)
    kal = kalibruj(gm, pw, cfg, punkty=KAL_ROG)
    _, _, g = graweruj(gm, kal["oz"], sm, cfg)
    dodaj("nierówna, garb w węźle → zagęszczenie", g, f"siatka {gm.nx}×{gm.ny}, {len(brak)} dodatkowych pkt")
    # garb między węzłami
    pw = S.nierowna(garb=(250.0, 190.0, 40.0, 0.8))
    m, sm = skanuj(pw, cfg)
    kal = kalibruj(m, pw, cfg, punkty=KAL_ROG)
    _, _, g = graweruj(m, kal["oz"], sm, cfg)
    dodaj("nierówna, garb MIĘDZY węzłami, siatka 100 mm", g, "OGRANICZENIE – mapa przechodzi walidację")
    zad = S.zadanie_tekstowe(glebokosc=GLEBOKOSC)
    x0, x1, y0, y1 = obszar_skrawania(zad)
    m25, sm = skanuj(pw, cfg, x0=x0 - 10, x1=x1 + 10, y0=y0 - 10, y1=y1 + 10, krok=25, maszyna=sm)
    kal = kalibruj(m25, pw, cfg, punkty=((60, 160), (70, 170), (80, 160)))
    _, _, g = graweruj(m25, kal["oz"], sm, cfg, zad)
    dodaj("ten sam garb, siatka 25 mm nad zadaniem", g, f"{m25.nx}×{m25.ny} = {m25.nx*m25.ny} pkt")
    # szum sondy i błąd kalibracji
    pw = S.nachylona()
    m, sm = skanuj(pw, cfg, szum_sondy=0.01, seed=7)
    kal = kalibruj(m, pw, cfg)
    _, _, g = graweruj(m, kal["oz"], sm, cfg)
    dodaj("pochylona, szum sondy σ = 0,01 mm", g)
    m, sm = skanuj(pw, cfg)
    kal = kalibruj(m, pw, cfg, blad_odczytu=0.10)
    _, _, g = graweruj(m, kal["oz"], sm, cfg)
    dodaj("pochylona, błąd kalibracji frezu +0,10 mm", g, "przenosi się 1:1 na głębokość")
    return wyn, pts0, pts1


def wykres_mapy(pts0, pts1, sciezka):
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True, constrained_layout=True)
    vmin, vmax = 0, max(d for *_, d in pts0)
    for ax, pts, tyt in ((axs[0], pts0, "bez korekty"), (axs[1], pts1, "z mapą (siatka 100 mm)")):
        sc = ax.scatter([p[0] for p in pts], [p[1] for p in pts], c=[p[2] for p in pts], s=2,
                        cmap="Blues", vmin=vmin, vmax=vmax)
        ax.set_title(f"Pochylona płyta, {tyt}", color=INK, fontsize=10, loc="left")
        ax.set_aspect("equal"); ax.set_xlabel("X [mm]", color=INK2)
        for s in ax.spines.values():
            s.set_color(GRID)
        ax.tick_params(colors=INK2, labelsize=8)
    axs[0].set_ylabel("Y [mm]", color=INK2)
    cb = fig.colorbar(sc, ax=axs, shrink=0.85)
    cb.set_label("głębokość dna rowka [mm] (zadana 0,8)", color=INK2)
    fig.savefig(sciezka, dpi=150)
    plt.close(fig)


def wykres_bledow(wyn, sciezka):
    fig, ax = plt.subplots(figsize=(9, 3.8), constrained_layout=True)
    nazwy = [w[0] for w in wyn if "BEZ" not in w[0]]
    st = [w[1] for w in wyn if "BEZ" not in w[0]]
    for k, s in enumerate(st):
        kol = ORANGE if s["bl"] > 0.15 else BLUE
        lo, hi = s["min"] - GLEBOKOSC, s["max"] - GLEBOKOSC
        if hi - lo < 0.004:
            lo, hi = lo - 0.002, hi + 0.002
        ax.plot([lo, hi], [k, k], color=kol, lw=8, solid_capstyle="round")
        ax.plot([s["sr"] - GLEBOKOSC], [k], "o", color="white", ms=4, mec=INK, mew=0.8)
        ax.text(max(hi, 0.15) + 0.012, k, f"max |błąd| {s['bl']:.3f}", va="center", fontsize=8, color=INK2)
    ax.axvspan(-0.15, 0.15, color="#efefef", zorder=0)
    ax.text(0, -0.75, "szare pole: ±0,15 mm (połowa kryterium 0,30 mm)", ha="center", va="bottom",
            fontsize=8, color=INK2)
    ax.set_yticks(range(len(st)), nazwy, fontsize=8, color=INK)
    ax.set_ylim(len(st) - 0.5, -1.0)
    ax.set_xlim(-0.2, 0.75)
    ax.set_xlabel("błąd głębokości dna względem prawdziwej powierzchni [mm] (min…max, kropka = średnia)",
                  color=INK2, fontsize=9)
    ax.grid(axis="x", color=GRID, lw=0.8); ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(colors=INK2, labelsize=8)
    fig.savefig(sciezka, dpi=150)
    plt.close(fig)


def main():
    cfg = Konfiguracja()
    wyn, pts0, pts1 = scenariusze(cfg)
    img = ROOT / "docs" / "img"
    img.mkdir(parents=True, exist_ok=True)
    wykres_mapy(pts0, pts1, img / "sym_glebokosc_xy.png")
    wykres_bledow(wyn, img / "sym_bledy.png")
    L = ["# 07. Symulacja autolevelu – wyniki (bez maszyny)", "",
         "> Wygenerowane przez `python scripts/sim_raport.py`. **To wynik obliczeń/symulacji, nie pomiar.**",
         "> Model: geometria powierzchni, pozycja frezu i stopki sondy, logika G38.x grblHAL, alarmy,",
         "> blokada wrzeciona. **Poza modelem:** ugięcie ramy i belki pod siłą skrawania, luzy, zużycie",
         "> i bicie diamentu, drgania, pył pod stopką sondy w trakcie pracy, rozszerzalność cieplna.",
         "> Te zjawiska sprawdza plan testów fizycznych (docs/06_plan_testow.md).", "",
         f"Zadanie testowe: kontury napisu „BETON” 336×70 mm + okrąg R70 (G2), głębokość {GLEBOKOSC} mm, ",
         "próbkowanie dna co 0,5 mm; błąd = (prawdziwa powierzchnia − Z ostrza) − 0,8.", "",
         "| scenariusz | próbek dna | głębokość min…max [mm] | średnia | max \\|błąd\\| | uwagi |",
         "|---|---:|---:|---:|---:|---|"]
    for nazwa, s, u in wyn:
        L.append(f"| {nazwa} | {s['n']} | {s['min']:.3f} … {s['max']:.3f} | {s['sr']:.3f} | "
                 f"**{s['bl']:.3f}** | {u} |")
    L += ["", "![błędy](img/sym_bledy.png)", "", "![głębokość XY](img/sym_glebokosc_xy.png)", "",
          "## Wnioski", "",
          "1. Na płycie płaskiej i pochylonej korekta odtwarza głębokość z dokładnością rzędu szumu sondy;",
          "   bez korekty ta sama pochylona płyta daje rowek od 0 (część liter w ogóle nie powstaje) do 3,4 mm.",
          "2. **Siatka widzi tylko to, co mierzy.** Lokalny garb (σ 40 mm) między węzłami siatki 100 mm",
          "   przechodzi walidację i daje błąd > kryterium. Dlatego procedura robocza to: siatka 100 mm",
          "   na cały obszar (poziomowanie, kontrola) + **siatka 25 mm nad obszarem zadania**",
          "   (`siatka --zadanie plik.nc --krok 25`). Kontrola wzrokowa/łatą przed skanem zostaje obowiązkowa.",
          "3. Błąd kalibracji Z frezu przenosi się 1:1 na głębokość – to dominujące źródło błędu",
          "   systematycznego; stąd 3 punkty kalibracji i limit rozrzutu 0,10 mm.",
          "4. Powtarzalność rozkładania sondy nie wpływa na głębokość (kalibracja „z mapy”),",
          "   wpływa tylko na weryfikację (tolerancja 0,10 mm) – patrz test",
          "   `test_powtarzalnosc_rozkladania_sondy_nie_wplywa_na_glebokosc`.",
          "5. Kryteria bezpieczeństwa (alarmy, blokada, brak ekstrapolacji) – tabela testów w docs/03.", ""]
    (ROOT / "docs" / "07_symulacja.md").write_text("\n".join(L), encoding="utf-8")
    for nazwa, s, u in wyn:
        print(f"{nazwa:55s} {s['min']:.3f}..{s['max']:.3f} bl {s['bl']:.3f}")


if __name__ == "__main__":
    main()
