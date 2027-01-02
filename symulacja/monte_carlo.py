"""Monte Carlo: który pistolet (rama+zamek ze stali nierdzewnej) da największe zadowolenie.

Dane twarde (waga, lufa, magazynek, cena, dostępność) pochodzą ze źródeł z rozmowy.
Oceny miękkie (celność, niezawodność, styl) to szacunki z recenzji/Reddita,
modelowane jako rozkłady normalne z niepewnością (sd). Pola oznaczone EST
nie miały źródła i są losowane z szerokiego przedziału.

Zasady modelu (po przeglądzie):
- Materiał to twardy warunek, nie losowanie: modele bez potwierdzenia, że rama
  i zamek są ze stali nierdzewnej, NIE wchodzą do rankingu. Są wypisywane
  osobno (MATERIAL_NIEZWERYFIKOWANY) do ręcznego sprawdzenia u producenta --
  po potwierdzeniu wystarczy usunąć je z tej listy.
- Budżet kupującego jest losowany raz na iterację i wspólny dla wszystkich
  modeli (ten sam kupujący porównuje całą listę).
- Obok P(najlepszy) liczona jest P(w 0,5 pkt od lidera) -- pokazuje modele
  praktycznie równie dobre, a nie tylko zwycięzcę.
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
N = 200_000
SEED = 42

# name, kaliber, waga_g(lo,hi), lufa_in, mag, cena(lo,hi), dostepnosc 0-1,
# niezawodnosc(m,sd), celnosc(m,sd), styl(m,sd), rdza(m,sd), uwaga
GUNS = [
    ("SIG P226 XFive Classic", "9mm", (1293, 1293), 5.0, 20, (2299.99, 2299.99), 0.80, (8.5, 1.2), (9.5, 0.5), (7.5, 1.0), (8.0, 0.5), "nowy"),
    ("Dan Wesson DWX", "9mm", (1276, 1276), 5.0, 19, (2500, 2999), 0.50, (8.0, 1.3), (9.3, 0.6), (8.5, 1.0), (8.0, 0.5), "brak na stanie"),
    ("FN High Power Stainless", "9mm", (1134, 1134), 4.7, 17, (1050.99, 1050.99), 1.00, (7.5, 1.3), (8.3, 0.8), (9.0, 0.7), (8.0, 0.5), "na stanie"),
    ("SIG P226 Elite Stainless", "9mm", (1196, 1196), 4.4, 15, (1000, 1400), 0.50, (9.0, 0.8), (8.0, 0.8), (8.5, 0.8), (8.0, 0.5), "używany"),
    ("CZ 75 B Stainless", "9mm", (1021, 1038), 4.6, 16, (806, 1500), 0.25, (9.0, 0.8), (8.0, 0.8), (9.0, 0.7), (8.0, 0.5), "wycofany"),
    ("S&W 5906", "9mm", (1000, 1150), 4.0, 15, (519, 700), 0.70, (9.0, 0.8), (7.3, 0.9), (7.5, 1.0), (8.0, 0.5), "używany; waga EST"),
    ("Kahr K9", "9mm", (655, 655), 3.5, 7, (810, 1013), 0.90, (7.5, 1.3), (6.0, 1.0), (4.0, 1.0), (8.0, 0.5), "nowy"),
    ("Kahr MK9", "9mm", (627, 627), 3.0, 7, (843.99, 843.99), 1.00, (6.5, 1.6), (5.0, 1.0), (4.0, 1.0), (8.0, 0.5), "na stanie"),
    ("Walther PPK/S Stainless", ".380", (666, 666), 3.3, 7, (969, 969), 0.60, (7.0, 1.3), (5.5, 1.0), (8.0, 1.0), (8.0, 0.5), "Last Production; waga katalogowa 23,6 oz"),
    ("SIG P232 SL", ".380", (500, 650), 3.6, 7, (440, 605), 0.60, (8.0, 1.2), (5.5, 1.0), (7.5, 1.0), (6.5, 1.5), "używany; waga EST, rama niepotwierdzona"),
    # --- 1911 / 2011 ze stali nierdzewnej (dodane po zmianie warunków: 1911 dopuszczone) ---
    ("Springfield Garrison 9mm 5\"", "9mm", (1077, 1077), 5.0, 9, (769, 927), 1.00, (8.0, 1.2), (8.5, 0.8), (8.0, 1.0), (8.0, 0.5), "nowy, na stanie"),
    ("Springfield Garrison 9mm 4.25\"", "9mm", (964, 964), 4.25, 9, (742.99, 799.99), 1.00, (8.0, 1.2), (8.2, 0.8), (8.0, 1.0), (8.0, 0.5), "nowy, na stanie"),
    ("Colt Competition 9mm", "9mm", (1050, 1150), 5.0, 9, (983.49, 1119), 0.90, (8.0, 1.2), (8.8, 0.7), (8.0, 1.0), (8.0, 0.5), "nowy; waga EST"),
    ("Dan Wesson Pointman Nine", "9mm", (1120, 1120), 5.0, 9, (1450, 1668), 0.80, (8.7, 1.0), (9.2, 0.6), (8.5, 1.0), (8.0, 0.5), "nowy"),
    ("S&W PC 1911 Pro 9mm", "9mm", (1168, 1168), 5.0, 10, (1586, 1850), 0.90, (8.5, 1.0), (9.0, 0.6), (8.0, 1.0), (8.0, 0.5), "nowy, na stanie"),
    ("Kimber Stainless II 9mm", "9mm", (1077, 1077), 5.0, 9, (899.99, 899.99), 0.70, (7.0, 1.5), (8.3, 0.9), (8.0, 1.0), (8.0, 0.5), "używany"),
    ("Kimber 2K11 Pro Stainless", "9mm", (992, 992), 4.25, 19, (1760.53, 1760.53), 0.90, (7.0, 1.6), (8.5, 1.2), (8.5, 1.0), (8.0, 0.5), "nowy, na stanie; chwyt nie stalowy"),
    ("Nighthawk NHC Classic 9mm", "9mm", (1046, 1046), 5.0, 8, (4599, 4599), 0.40, (9.0, 0.8), (9.6, 0.4), (8.0, 1.0), (8.0, 0.5), "brak na stanie"),
    ("RIA Rock Standard CS 9mm", "9mm", (1021, 1021), 3.5, 8, (639.99, 639.99), 0.60, (7.5, 1.3), (7.5, 1.0), (8.0, 1.0), (8.0, 0.5), "materiał ramy niepotwierdzony"),
    ("Sarsilmaz SAR 7/24", "9mm", (1077, 1123), 4.0, 17, (999.99, 999.99), 0.90, (8.0, 1.3), (8.7, 0.8), (8.0, 1.0), (8.0, 0.5), "nowy; zamek do potwierdzenia"),
]

CRIT = ["celność", "odrzut", "niezawodność", "magazynek", "cena", "styl", "dostępność", "noszenie", "rdza"]
SCENARIOS = {
    "Zawody / celność":        [.28, .20, .15, .10, .10, .05, .05, .02, .05],
    "Noszenie na co dzień":    [.05, .10, .25, .02, .10, .05, .08, .30, .05],
    "Jeden do wszystkiego":    [.15, .15, .20, .05, .10, .08, .07, .15, .05],
    "Twój profil (z rozmowy)": [.22, .18, .15, .05, .08, .10, .05, .10, .07],
    "Losowy kupujący":         None,  # wagi zupełnie losowe (Dirichlet 1,...,1)
}
# Twardy warunek: rama i zamek ze stali nierdzewnej. Modele bez potwierdzenia
# producenta nie są karane losowo, tylko wyłączone z rankingu do weryfikacji.
MATERIAL_NIEZWERYFIKOWANY = {
    "SIG P232 SL": "rama niepotwierdzona (brak potwierdzenia SIG)",
    "RIA Rock Standard CS 9mm": "materiał ramy niepotwierdzony",
    "Sarsilmaz SAR 7/24": "materiał zamka do potwierdzenia",
}
CAL_IMPULSE = {"9mm": 1.0, ".380": 0.68}  # przybliżony stosunek impulsu odrzutu
BUDGET_MEDIAN = 1300  # USD, rozkład lognormalny (sigma 0,4)


def clip(x):
    return np.clip(x, 0, 10)


def split_by_material(guns=GUNS):
    """Dzieli modele na (zweryfikowane, niezweryfikowane) wg twardego warunku materiału."""
    verified = [g for g in guns if g[0] not in MATERIAL_NIEZWERYFIKOWANY]
    unverified = [g for g in guns if g[0] in MATERIAL_NIEZWERYFIKOWANY]
    return verified, unverified


def sample_scores(rng, g, n, budget):
    """Losuje oceny kryteriów dla jednego modelu.

    `budget` to tablica budżetu kupującego wspólna dla wszystkich modeli
    w danej iteracji (ten sam kupujący porównuje całą listę).
    """
    budget = np.asarray(budget, dtype=float)
    if budget.shape != (n,):
        raise ValueError(f"budget musi mieć kształt ({n},), ma {budget.shape}")
    name, cal, (wlo, whi), barrel, cap, (plo, phi), avail, rel, acc, sty, rust, _ = g
    w = rng.uniform(wlo, whi, n) if whi > wlo else np.full(n, float(wlo))
    price = rng.uniform(plo, phi, n) if phi > plo else np.full(n, plo)
    felt = CAL_IMPULSE[cal] / (w / 1000)                      # impuls / masa
    recoil = clip(10 * (1.6 - felt) / (1.6 - 0.7) + rng.normal(0, 0.5, n))
    carry = clip(10 * (1300 - w) / (1300 - 550) - 0.8 * max(barrel - 3.0, 0))
    price_s = 10 / (1 + np.exp((price - budget) / 250))
    rel_s = clip(rng.normal(*rel, n))
    s = np.stack([
        clip(rng.normal(*acc, n)), recoil, rel_s,
        np.full(n, min(cap, 20) / 20 * 10), price_s,
        clip(rng.normal(*sty, n)), np.full(n, 10 * avail), carry,
        clip(rng.normal(*rust, n)),
    ], axis=1)
    lemon = rng.random(n) < np.clip((10 - rel_s) / 30, 0, 0.3)  # trafiony „bubel”
    return s, np.where(lemon, 0.6, 1.0)


def simulate(n=N, seed=SEED):
    """Pełna symulacja; zwraca słownik gotowy do zapisu jako wyniki.json."""
    rng = np.random.default_rng(seed)
    guns, unverified = split_by_material()
    results = {}
    for scen, base in SCENARIOS.items():
        alpha = np.ones(len(CRIT)) if base is None else np.array(base) * 40
        W = rng.dirichlet(alpha, n)                           # niepewność preferencji
        budget = rng.lognormal(np.log(BUDGET_MEDIAN), 0.4, n)  # jeden budżet na iterację
        sat = np.empty((n, len(guns)))
        for j, g in enumerate(guns):
            s, lemon = sample_scores(rng, g, n, budget)
            sat[:, j] = (W * s).sum(1) * lemon
        best = sat.argmax(1)
        near = sat >= sat.max(1, keepdims=True) - 0.5
        rows = []
        for j, g in enumerate(guns):
            rows.append({
                "model": g[0], "kaliber": g[1], "uwaga": g[11],
                "p_najlepszy": float((best == j).mean()),
                "p_blisko_lidera": float(near[:, j].mean()),
                "srednie_zadowolenie": float(sat[:, j].mean()),
                "p10": float(np.percentile(sat[:, j], 10)),
                "p90": float(np.percentile(sat[:, j], 90)),
            })
        rows.sort(key=lambda r: -r["p_najlepszy"])
        results[scen] = rows
    return {
        "N": n, "seed": seed, "kryteria": CRIT, "wagi": SCENARIOS,
        "pominiete_niezweryfikowane": [
            {"model": g[0], "kaliber": g[1], "powod": MATERIAL_NIEZWERYFIKOWANY[g[0]]}
            for g in unverified
        ],
        "wyniki": results,
    }


def main():
    payload = simulate()
    out = HERE / "wyniki.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for scen, rows in payload["wyniki"].items():
        print(f"\n== {scen} ==")
        for r in rows[:5]:
            print(f"{r['model']:32s} P(najlepszy)={r['p_najlepszy']*100:5.1f}%  "
                  f"P(≤0,5 od lidera)={r['p_blisko_lidera']*100:4.0f}%  "
                  f"zadowolenie={r['srednie_zadowolenie']:.2f}/10 (P10 {r['p10']:.2f}, P90 {r['p90']:.2f})")
    print("\nPominięte do weryfikacji materiału (poza rankingiem):")
    for p in payload["pominiete_niezweryfikowane"]:
        print(f"- {p['model']}: {p['powod']}")
    print(f"\nZapisano {out}")


if __name__ == "__main__":
    main()
