"""Raport symulacji ustawienia Z na drewnie -> docs/05_symulacja.md (+ docs/img/sym_drewno_granica.png).

Uruchom (z katalogu cnc-drewno): python scripts/sim_drewno.py   (deterministyczny – stałe ziarna)

Co jest symulowane: ruchy i sondowanie na wirtualnej maszynie grblHAL (symulator z wersji do betonu
+ makro krążka), wysokość dna rowka względem prawdziwej powierzchni. Czego NIE ma: fizyki skrawania,
ugięć (są w docs/02), luzów, błędu bicia frezu, odkształcenia drewna od wilgoci.
"""
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import parametry as P  # noqa: E402
from alw import cfg_drewno  # noqa: E402
from alw import krazek as K  # noqa: E402
from alw import miedzywezly as MW  # noqa: E402
from alw.przebieg_drewno import (GLEBOKOSC, graweruj_mapa, graweruj_plasko, kalibruj, maszyna_z_krazkiem,  # noqa: E402
                                 plaskosc, skanuj, sonduj_punkty, z0_krazkiem, zadanie)
from alw.sim_drewno import garb, plyta  # noqa: E402

K0 = K.Krazek(h=P.KRAZEK_H, zakres=P.KRAZEK_ZAKRES)
OBSZAR_25 = (100.0, 300.0, 100.0, 500.0)    # obszar zadania z garbem (siatka 25 mm)
PK = ((60, 520), (70, 530), (80, 520))      # punkty kalibracji offsetu sondy (z dala od zadania)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"


def f(v, n=3):
    return f"{v:.{n}f}".replace(".", ",")


def blad(g):
    return max(abs(d - GLEBOKOSC) for d in g)


def plaskie(cfg):
    """Tryb płaski: krążek Z0 + test 5 punktów + plik z blokadami."""
    wyn = []
    for opis, pw in [("płaska (MDF/sklejka)", plyta(z0=2.0)),
                     ("klin: deska zmienia grubość o 0,2 mm na 400 mm (rama stoi na płycie, więc liczy się tylko to)",
                      plyta(ax=0.0005, ay=0.0003)),
                     ("wygięta 0,15 mm na 600 mm", plyta(bow=0.15)),
                     ("wygięta 0,5 mm na 600 mm (deska paczona)", plyta(bow=0.5))]:
        sm = z0_krazkiem(maszyna_z_krazkiem(pw, K0, szum_sondy=0.005, seed=1), K0)
        p = plaskosc(sm, K0, P.TOL_Z)
        _, info, g = graweruj_plasko(sm, cfg)
        wyn.append((opis, p["rozrzut"], p["ok"], blad(g), len(g), info["raport"].blokady_sondy))
    return wyn


def blad_mapy(pw, m, obszar=(0, 400, 0, 600), krok=5.0):
    """Maks. |powierzchnia − mapa| po odjęciu stałego przesunięcia (offset sondy) na gęstej siatce."""
    x0, x1, y0, y1 = obszar
    r = []
    y = y0
    while y <= y1:
        x = x0
        while x <= x1:
            r.append(pw.z(x, y) - m.z_interp(x, y))
            x += krok
        y += krok
    r.sort()
    med = r[len(r) // 2]
    return max(abs(v - med) for v in r)


def mapa_garb(cfg):
    """Garb między węzłami (ten sam problem co w PR #17): bez testu i z testem."""
    pw = garb(plyta(ax=0.002), 250.0, 150.0, 25.0, 0.4)
    m, sm = skanuj(pw, cfg, krok=100, sonda_dx=P.SONDA_DX)
    m.waliduj(cfg)
    kal = kalibruj(m, pw, cfg, punkty=PK)
    _, _, g0 = graweruj_mapa(m, kal["oz"], sm, cfg, zadanie(GLEBOKOSC), GLEBOKOSC)
    n0 = m.nx * m.ny
    son = lambda pts: sonduj_punkty(sm, pts, cfg)  # noqa: E731
    m2, hist = MW.przebieg(m, son, P.TOL_MIEDZYWEZLY)
    m2.waliduj(cfg)
    kal = kalibruj(m2, pw, cfg, punkty=PK)
    _, _, g1 = graweruj_mapa(m2, kal["oz"], sm, cfg, zadanie(GLEBOKOSC), GLEBOKOSC)
    return {"bez": blad(g0), "z": blad(g1), "wezly0": n0, "wezly1": m2.nx * m2.ny, "hist": hist}


def falszywe_alarmy(cfg, n=20, szum=0.01):
    ile = 0
    for seed in range(1, n + 1):
        pw = plyta(ax=0.003, ay=-0.002, bow=0.2)
        m, sm = skanuj(pw, cfg, krok=100, sonda_dx=P.SONDA_DX, szum_sondy=szum, seed=seed)
        _, hist = MW.przebieg(m, lambda pts: sonduj_punkty(sm, pts, cfg), P.TOL_MIEDZYWEZLY)
        ile += hist[0]["zle"] > 0
    return ile, n


def _mapa_z_testem(pw, cfg, obszar, krok):
    m, sm = skanuj(pw, cfg, *obszar, krok=krok, sonda_dx=P.SONDA_DX)
    m2, hist = MW.przebieg(m, lambda pts: sonduj_punkty(sm, pts, cfg), P.TOL_MIEDZYWEZLY)
    return m, m2, hist


def granica(cfg, wysokosci=(0.1, 0.2, 0.4), sigmy=(8.0, 12.0, 20.0, 35.0), n_pol=8):
    """Granica wykrywalności: garb (h, σ) w n_pol losowych miejscach obszaru zadania.

    Strategie (najgorszy błąd mapy z n_pol miejsc):
      bez  – mapa 100 mm, sama walidacja węzłów (jak PR #17),
      t100 – mapa 100 mm + test między węzłami z lokalnym zagęszczaniem,
      reg  – jak t100, a gdy test zgłosił cokolwiek: mapa 25 mm nad obszarem zadania + test,
      d25  – od razu mapa 25 mm nad obszarem zadania + test (materiał z sękami)."""
    rnd = random.Random(7)
    pola = [(rnd.uniform(120, 280), rnd.uniform(120, 480)) for _ in range(n_pol)]
    tab = {}
    for h in wysokosci:
        for sg in sigmy:
            w = {"wykr": 0, "bez": 0.0, "t100": 0.0, "reg": 0.0, "d25": 0.0}
            for (x, y) in pola:
                pw = garb(plyta(), x, y, sg, h)
                m, m2, hist = _mapa_z_testem(pw, cfg, (0, 400, 0, 600), 100)
                w["bez"] = max(w["bez"], blad_mapy(pw, m, OBSZAR_25))
                bt = blad_mapy(pw, m2, OBSZAR_25)
                w["t100"] = max(w["t100"], bt)
                _, m25, _ = _mapa_z_testem(pw, cfg, OBSZAR_25, 25)
                b25 = blad_mapy(pw, m25, OBSZAR_25)
                w["d25"] = max(w["d25"], b25)
                wykryty = hist[0]["zle"] > 0
                w["wykr"] += wykryty
                w["reg"] = max(w["reg"], b25 if wykryty else bt)
            w["wykr"] /= len(pola)
            tab[(h, sg)] = w
    return tab, pola


def wykres(tab, wysokosci, sigmy, sciezka):
    """Najgorszy błąd mapy dla h = max(wysokosci) w funkcji σ – cztery strategie."""
    h = max(wysokosci)
    fig, ax = plt.subplots(figsize=(7.6, 4.4), constrained_layout=True)
    styl = [("bez", "mapa 100 mm, walidacja węzłów (PR #17)", "#9ec5f4", "-o"),
            ("t100", "+ test między węzłami", BLUE, "-o"),
            ("reg", "+ reguła: wykryto ⇒ 25 mm + test", "#1a4f91", "-s"),
            ("d25", "od razu 25 mm + test", INK, "--D")]
    for k, et, kol, st in styl:
        ys = [tab[(h, sg)][k] for sg in sigmy]
        ax.plot(sigmy, ys, st, color=kol, lw=2, ms=6, label=et)
    ax.axhline(P.TOL_Z, color=ORANGE, lw=1.5, ls="--")
    ax.text(sigmy[-1], P.TOL_Z + 0.008, f"tolerancja Z {f(P.TOL_Z, 2)} mm", color=INK2, fontsize=8, ha="right")
    ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.92), fontsize=8, frameon=False)
    ax.set_xlabel("szerokość garbu σ [mm]", color=INK2)
    ax.set_ylabel("najgorszy błąd mapy [mm]", color=INK2)
    ax.set_title(f"Garb {f(h, 1)} mm w losowym miejscu obszaru zadania (8 położeń)", loc="left", fontsize=10,
                 color=INK)
    ax.grid(color=GRID)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(sciezka, dpi=150)
    plt.close(fig)


def main():
    cfg = cfg_drewno()
    L = ["# 05. Symulacja ustawienia Z (wygenerowane)", "",
         "> Generuje `python scripts/sim_drewno.py`. Wirtualna maszyna grblHAL (symulator z PR #17 + makro "
         "krążka `G38.2` → `G10 L20 P1`), zadanie: napis „DREWNO” + okrąg, V-carve głębokości "
         f"{f(GLEBOKOSC, 1)} mm. **To symulacja geometrii i logiki, nie pomiar** – nie ma tu ugięć (docs/02), "
         "luzów ani bicia frezu.", "",
         "## 1. Tryb płaski: krążek Z0 + test płaskości 5 punktów", "",
         f"Krążek h = {f(P.KRAZEK_H, 1)} mm, szum czujnika ±0,005 mm. Decyzja: rozrzut 5 punktów ≤ "
         f"{f(P.TOL_Z, 2)} mm → jedno Z0; więcej → mapa albo wyrównanie materiału.", "",
         "| powierzchnia | rozrzut 5 pkt [mm] | decyzja | błąd głębokości w trybie płaskim [mm] | "
         "punktów rowka | blokady G38.5 w pliku |", "|---|---:|---|---:|---:|---:|"]
    for (opis, rozrzut, ok, bl, n, bk) in plaskie(cfg):
        L.append(f"| {opis} | {f(rozrzut)} | {'jedno Z0' if ok else '**mapa**'} | {f(bl)} | {n} | {bk} |")
    L += ["", "Wniosek: test 5 punktów rozróżnia przypadki, w których jedno Z0 wystarcza, od takich, gdzie "
          "błąd głębokości przekroczyłby tolerancję. Rozrzut jest dolnym oszacowaniem błędu (5 punktów nie "
          "widzi garbu między nimi) – dlatego przy płytach nierównych jest mapa z testem niżej.", ""]

    mg = mapa_garb(cfg)
    L += ["## 2. Opcjonalna mapa: garb między węzłami", "",
          "Ten sam przypadek, który w wersji do betonu przechodził walidację (docs/07 PR #17): garb 0,4 mm, "
          "σ 25 mm, w środku komórki siatki 100 mm.", "",
          "| wariant | węzłów mapy | błąd głębokości [mm] |", "|---|---:|---:|",
          f"| mapa 100 mm, sama walidacja węzłów | {mg['wezly0']} | **{f(mg['bez'])}** |",
          f"| + test środków komórek i krawędzi → zagęszczenie → pomiar brakujących | {mg['wezly1']} | "
          f"**{f(mg['z'])}** |", "", "Przebieg testu:", "",
          "| runda | punktów testu | złych | max reszta [mm] | węzłów |", "|---|---:|---:|---:|---:|"]
    for h in mg["hist"]:
        if "punkty" in h:
            L.append(f"| {h['runda']} | {h['punkty']} | {h['zle']} | {f(h['max_abs'])} | {h['wezly']} |")
    fa, n = falszywe_alarmy(cfg)
    L += ["", f"Fałszywe alarmy: płyta pochylona i wygięta 0,2 mm, szum sondy ±0,01 mm, {n} ziaren → "
          f"**{fa}/{n}** razy test kazał zagęszczać (tol {f(P.TOL_MIEDZYWEZLY, 2)} mm). Wiór pod sondą widoczny "
          "tylko w pierwszym pomiarze jest odrzucany przez ponowny pomiar (test `test_wior_pod_sonda_...`).", ""]

    wys, sig = (0.1, 0.2, 0.4), (8.0, 12.0, 20.0, 35.0)
    tab, pola = granica(cfg, wys, sig)
    (ROOT / "docs" / "img").mkdir(parents=True, exist_ok=True)
    wykres(tab, wys, sig, ROOT / "docs" / "img" / "sym_drewno_granica.png")
    b = lambda v: f"**{f(v, 2)}**" if v > P.TOL_Z else f(v, 2)  # noqa: E731
    L += ["## 3. Granica wykrywalności – która strategia mapy wystarcza", "",
          f"Garb h × σ (gaussowski) w {len(pola)} losowych miejscach obszaru zadania (ziarno 7). Błąd mapy = "
          "maks. |powierzchnia − mapa| na siatce 5 mm w obszarze zadania po odjęciu stałego offsetu sondy; "
          "w tabeli najgorszy z 8 położeń. **Pogrubione = ponad tolerancję Z** "
          f"({f(P.TOL_Z, 2)} mm).", "",
          "| h [mm] | σ [mm] | test 100 mm coś zgłosił | 100 mm, walidacja węzłów (PR #17) | 100 mm + test | "
          "+ reguła: zgłoszono ⇒ 25 mm + test | od razu 25 mm + test |", "|---:|---:|---:|---:|---:|---:|---:|"]
    for h in wys:
        for sg in sig:
            w = tab[(h, sg)]
            L.append(f"| {f(h, 2)} | {sg:g} | {w['wykr'] * 100:.0f} % | {b(w['bez'])} | {b(w['t100'])} | "
                     f"{b(w['reg'])} | {b(w['d25'])} |")
    nie = lambda k: [(h, sg) for (h, sg), w in tab.items() if w[k] > P.TOL_Z]  # noqa: E731
    lst = lambda xs: ", ".join(f"h {f(h, 2)}/σ {sg:g}" for h, sg in sorted(xs)) or "nic"  # noqa: E731
    L += ["", "![granica](img/sym_drewno_granica.png)", "", "Odczyt:", "",
          f"- Sama walidacja węzłów przepuszcza garby między węzłami (ponad tolerancją: {lst(nie('bez'))}).",
          f"- Test między węzłami na mapie 100 mm: ponad tolerancją zostaje {lst(nie('t100'))}. Wąskie garby "
          "są wykrywane rzadko (kolumna „zgłosił”) – leżą między punktami testu (co 50 mm).",
          f"- Reguła „zgłoszono ⇒ 25 mm + test”: {lst(nie('reg'))}.",
          f"- Od razu 25 mm + test nad obszarem zadania: {lst(nie('d25'))}.",
          "", "**Wniosek dla procedury (docs/04):** lokalne zagęszczanie z mapy 100 mm nie wystarcza dla garbów "
          "węższych niż ~σ 20 mm – test widzi je za rzadko. Mapa w wariancie do drewna = **od razu siatka 25 mm "
          "+ test między węzłami, tylko nad obszarem zadania** (dla obszaru 200 × 400 mm: 9 × 17 = 153 punkty, "
          "przy ~8 s na punkt ok. 20 min). Mapa 100 mm + test służy tylko do przeglądu całej płyty (czy jest "
          "wichrowata). Garb węższy niż odstęp punktów (kropla kleju, przyklejony wiór; w tabeli h 0,4/σ 8) "
          "zostaje niewidoczny dla każdej siatki – przed pomiarem powierzchnię pod napisem oczyścić i obejrzeć.", ""]
    (ROOT / "docs" / "05_symulacja.md").write_text("\n".join(L), encoding="utf-8")
    print(f"zapisano docs/05_symulacja.md; garb: {mg['bez']:.3f} -> {mg['z']:.3f} mm; fałszywe alarmy {fa}/{n}; "
          f"ponad tol.: test100 {len(nie('t100'))}, reguła {len(nie('reg'))}, 25+test {len(nie('d25'))}")


if __name__ == "__main__":
    main()
