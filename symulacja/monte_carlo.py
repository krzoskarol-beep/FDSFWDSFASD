"""Monte Carlo: który pistolet (rama+zamek ze stali nierdzewnej) da największe zadowolenie.

Dane twarde (waga, lufa, magazynek, cena, dostępność) pochodzą ze źródeł z rozmowy.
Oceny miękkie (celność, niezawodność, styl) to szacunki z recenzji/Reddita,
modelowane jako rozkłady normalne z niepewnością (sd). Pola oznaczone EST
nie miały źródła i są losowane z szerokiego przedziału.
"""
import json
import numpy as np

rng = np.random.default_rng(42)
N = 200_000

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
    ("Walther PPK/S Stainless", ".380", (539, 567), 3.3, 7, (969, 969), 0.60, (7.0, 1.3), (5.5, 1.0), (8.0, 1.0), (8.0, 0.5), "Last Production"),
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
# Ryzyko, że rama NIE jest ze stali nierdzewnej (brak potwierdzenia producenta).
# Jeśli tak wyjdzie, broń nie spełnia Twojego twardego warunku -> zadowolenie x0.5.
MATERIAL_RISK = {"SIG P232 SL": 0.5, "RIA Rock Standard CS 9mm": 0.3, "Sarsilmaz SAR 7/24": 0.15, "S&W 5906": 0.05, "SIG P226 Elite Stainless": 0.05}
CAL_IMPULSE = {"9mm": 1.0, ".380": 0.68}  # przybliżony stosunek impulsu odrzutu

def clip(x): return np.clip(x, 0, 10)

def sample_scores(g, n):
    name, cal, (wlo, whi), barrel, cap, (plo, phi), avail, rel, acc, sty, rust, _ = g
    w = rng.uniform(wlo, whi, n) if whi > wlo else np.full(n, float(wlo))
    price = rng.uniform(plo, phi, n) if phi > plo else np.full(n, plo)
    felt = CAL_IMPULSE[cal] / (w / 1000)                      # impuls / masa
    recoil = clip(10 * (1.6 - felt) / (1.6 - 0.7) + rng.normal(0, 0.5, n))
    carry = clip(10 * (1300 - w) / (1300 - 550) - 0.8 * max(barrel - 3.0, 0))
    budget = rng.lognormal(np.log(1300), 0.4, n)
    price_s = 10 / (1 + np.exp((price - budget) / 250))
    rel_s = clip(rng.normal(*rel, n))
    s = np.stack([
        clip(rng.normal(*acc, n)), recoil, rel_s,
        np.full(n, min(cap, 20) / 20 * 10), price_s,
        clip(rng.normal(*sty, n)), np.full(n, 10 * avail), carry,
        clip(rng.normal(*rust, n)),
    ], axis=1)
    lemon = rng.random(n) < np.clip((10 - rel_s) / 30, 0, 0.3)  # trafiony „bubel”
    wrong_mat = rng.random(n) < MATERIAL_RISK.get(name, 0.0)
    return s, np.where(lemon, 0.6, 1.0) * np.where(wrong_mat, 0.5, 1.0)

results = {}
for scen, base in SCENARIOS.items():
    alpha = np.ones(len(CRIT)) if base is None else np.array(base) * 40
    W = rng.dirichlet(alpha, N)                               # niepewność preferencji
    sat = np.empty((N, len(GUNS)))
    for j, g in enumerate(GUNS):
        s, lemon = sample_scores(g, N)
        sat[:, j] = (W * s).sum(1) * lemon
    best = sat.argmax(1)
    rows = []
    for j, g in enumerate(GUNS):
        rows.append({
            "model": g[0], "kaliber": g[1], "uwaga": g[11],
            "p_najlepszy": float((best == j).mean()),
            "srednie_zadowolenie": float(sat[:, j].mean()),
            "p10": float(np.percentile(sat[:, j], 10)),
            "p90": float(np.percentile(sat[:, j], 90)),
        })
    rows.sort(key=lambda r: -r["p_najlepszy"])
    results[scen] = rows

json.dump({"N": N, "kryteria": CRIT, "wagi": SCENARIOS, "wyniki": results},
          open("/home/user/FDSFWDSFASD/symulacja/wyniki.json", "w"), ensure_ascii=False, indent=1)
for scen, rows in results.items():
    print(f"\n== {scen} ==")
    for r in rows[:5]:
        print(f"{r['model']:26s} P(najlepszy)={r['p_najlepszy']*100:5.1f}%  "
              f"zadowolenie={r['srednie_zadowolenie']:.2f}/10 (P10 {r['p10']:.2f}, P90 {r['p90']:.2f})")
