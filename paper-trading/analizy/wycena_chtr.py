"""Wycena długoterminowa Charter Communications (CHTR) — 8.12.2026, po zamknięciu (178,39 $).

Dane wejściowe z raportu za III kw. 2026 (ir.charter.com, 6.11.2026) i z Yahoo (8.12.2026); źródła w raporcie
`chtr-wycena-2026-12-08.md`. Wszystkie kwoty w mld $, chyba że napisano inaczej. Uruchomienie bez sieci.

Metody: DCF (FCFF, 5 lat, wartość końcowa = średnia z Gordona i mnożnika EV/EBITDA), wycena porównawcza,
scenariusze, tabela wrażliwości i Monte Carlo niepewnych założeń (20 000 losowań).
"""
from __future__ import annotations

import numpy as np

PRICE = 178.39
# --- rok bazowy 2026 pro forma (Charter + Cox od 1.01.2024) ---
REV0 = 66.4            # ok. 4 × 16,5 mld (III kw. pro forma 16,505); LTM skorygowana EBITDA 27,3 / marża ~41%
EBITDA0 = 27.30        # pro forma LTM skorygowana EBITDA (raport III kw.: 27 299 mln)
CAPEX0 = 13.0          # wytyczna: pro forma capex 2026 ok. 13,0 mld bez kosztów przejściowych
DA_PCT = 0.16          # amortyzacja / przychody (Charter 2025: 8,7 / 55)
TAX = 0.24             # podatek od EBIT
NWC = 0.5              # roczne zaangażowanie kapitału obrotowego (Charter 2022–2025: 0,4–1,0)
# --- most od EV do kapitału zwykłego ---
DEBT = 108.6           # nominał długu 30.09.2026
CASH = 0.573
PREF = 6.0             # uprzywilejowane jednostki Cox (6,875%, zamiana daleko powyżej kursu) — traktowane jak dług
SHARES = 165.0         # mln akcji A + jednostek zwykłych Charter Holdings (Cox 33,6; Advance/Newhouse) — szacunek
YEARS = 5


def project(g_rev, margin_t, capex_pct_t, years=YEARS):
    """Przychody rosną o g_rev rocznie; marża EBITDA dochodzi do margin_t w 2 lata (oszczędności 3 mld do poł. 2028);
    capex schodzi z 13,0 mld do capex_pct_t przychodów w 2 lata (koniec budowy sieci wiejskiej od 2027)."""
    rev, fcff, ebitda = REV0, [], []
    m0, c0 = EBITDA0 / REV0, CAPEX0 / REV0
    for y in range(1, years + 1):
        rev *= 1 + g_rev
        w = min(y / 2, 1.0)
        m = m0 + (margin_t - m0) * w
        c = c0 + (capex_pct_t - c0) * w
        e = rev * m
        ebit = e - rev * DA_PCT
        fcff.append(ebit * (1 - TAX) + rev * DA_PCT - rev * c - NWC)
        ebitda.append(e)
    return np.array(fcff), np.array(ebitda)


def value(g_rev, margin_t, capex_pct_t, wacc, g_term, exit_mult):
    fcff, ebitda = project(g_rev, margin_t, capex_pct_t)
    disc = (1 + wacc) ** np.arange(1, YEARS + 1)
    tv_g = fcff[-1] * (1 + g_term) / (wacc - g_term)
    tv_x = ebitda[-1] * exit_mult
    tv = 0.5 * (tv_g + tv_x)
    ev = (fcff / disc).sum() + tv / disc[-1]
    eq = ev - DEBT + CASH - PREF
    return {"ev": ev, "price": eq / SHARES * 1000, "fcff": fcff, "ebitda": ebitda, "tv_share": tv / disc[-1] / ev,
            "tv_g": tv_g, "tv_x": tv_x}


# Baza = obecne trendy trwają: przychody pro forma −1,5% r/r (III kw. 2026), oszczędności 3 mld w większości zjedzone
# przez spadek wysokomarżowego internetu i TV (marża 41,1% → 41,5%), capex 17% przychodów po końcu budowy wiejskiej,
# biznes dojrzały bez wzrostu w nieskończoność (g = 0%), mnożnik wyjścia jak Comcast dziś (~5,0x) + 0,5x.
# Pierwsza wersja (przychody −0,5%, marża 42,5%, g 1%, WACC 7%, mnożnik 6x) dawała 409 $ — za optymistyczna wobec
# spadku EBITDA pro forma o 4% r/r; zostawiona w raporcie jako wariant „plan zarządu się udaje”.
BASE = dict(g_rev=-0.015, margin_t=0.415, capex_pct_t=0.170, wacc=0.075, g_term=0.000, exit_mult=5.5)
BULL = dict(g_rev=0.005, margin_t=0.435, capex_pct_t=0.155, wacc=0.070, g_term=0.010, exit_mult=6.5)
BEAR = dict(g_rev=-0.030, margin_t=0.390, capex_pct_t=0.185, wacc=0.085, g_term=-0.015, exit_mult=4.5)
PLAN = dict(g_rev=-0.005, margin_t=0.425, capex_pct_t=0.165, wacc=0.070, g_term=0.010, exit_mult=6.0)


def relative():
    """Mnożniki z Yahoo 8.12.2026. Cable One pominięty (kurs 1,72 $ — dane niewiarygodne), Altice/WOW bez danych."""
    peers = {"CMCSA": (5.05, 7.76), "VZ": (7.57, 9.24), "T": (7.46, 8.81), "TMUS": (8.26, 11.60)}
    ev_eb = np.median([v[0] for v in peers.values()])
    pe = np.median([v[1] for v in peers.values()])
    disc = 0.75          # kablówka z ubywającymi klientami internetu: -25% do operatorów komórkowych (Comcast ~5,0x)
    ev = ev_eb * disc * EBITDA0
    p_ebitda = (ev - DEBT + CASH - PREF) / SHARES * 1000
    eps_fwd = 45.59      # średnia analityków na 2027 (rozrzut 28–79) — mocno niepewna
    p_pe = pe * disc * eps_fwd
    rev_mult = np.median([1.376, 2.827, 2.659, 3.115]) * disc
    p_rev = (rev_mult * REV0 - DEBT + CASH - PREF) / SHARES * 1000
    return {"ev_ebitda_mult": ev_eb * disc, "pe_mult": pe * disc, "ev_rev_mult": rev_mult,
            "p_ebitda": p_ebitda, "p_pe": p_pe, "p_rev": p_rev, "price": float(np.median([p_ebitda, p_pe, p_rev]))}


def monte_carlo(n=20000, seed=7):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        wacc = rng.normal(0.075, 0.006)
        g_term = min(rng.normal(0.000, 0.0075), wacc - 0.02)
        p = value(rng.normal(-0.015, 0.012), rng.normal(0.415, 0.018), rng.normal(0.170, 0.012), wacc, g_term,
                  max(rng.normal(5.5, 0.8), 3.5))["price"]
        out.append(p)
    return np.array(out)


def market_implied():
    ev = SHARES / 1000 * PRICE + DEBT - CASH + PREF
    # jaki stały roczny wzrost (spadek) przychodów, przy reszcie założeń bazowych, daje dzisiejszy kurs
    lo, hi = -0.15, 0.05
    for _ in range(60):
        mid = (lo + hi) / 2
        g = dict(BASE, g_rev=mid, g_term=min(mid, 0.0))
        lo, hi = (mid, hi) if value(**g)["price"] < PRICE else (lo, mid)
    return {"ev": ev, "ev_ebitda": ev / EBITDA0, "leverage": DEBT / EBITDA0, "equity_share": SHARES / 1000 * PRICE / ev,
            "implied_g": (lo + hi) / 2}


if __name__ == "__main__":
    mi = market_implied()
    print(f"Rynek: EV {mi['ev']:.1f} mld, EV/EBITDA {mi['ev_ebitda']:.2f}x, dług/EBITDA {mi['leverage']:.2f}x, "
          f"kapitał akcyjny = {mi['equity_share']*100:.0f}% EV; kurs zakłada spadek przychodów "
          f"{mi['implied_g']*100:.1f}% rocznie przy reszcie założeń bazowych")
    b = value(**BASE)
    print("\nDCF bazowy: FCFF 2027–2031 (mld $):", " ".join(f"{x:.1f}" for x in b["fcff"]),
          "| EBITDA:", " ".join(f"{x:.1f}" for x in b["ebitda"]))
    print(f"EV {b['ev']:.1f} mld, udział wartości końcowej {b['tv_share']*100:.0f}% "
          f"(Gordon {b['tv_g']:.0f}, mnożnik {b['tv_x']:.0f}), cena {b['price']:.0f} $")
    for name, s in (("byk", BULL), ("plan zarządu", PLAN), ("baza", BASE), ("niedźwiedź", BEAR)):
        print(f"scenariusz {name}: {value(**s)['price']:.0f} $")
    r = relative()
    print(f"\nPorównawcza: EV/EBITDA {r['ev_ebitda_mult']:.2f}x → {r['p_ebitda']:.0f} $, "
          f"P/E {r['pe_mult']:.1f}x → {r['p_pe']:.0f} $, EV/Przychody {r['ev_rev_mult']:.2f}x → {r['p_rev']:.0f} $; "
          f"mediana {r['price']:.0f} $")
    blend = 0.5 * b["price"] + 0.5 * r["price"]
    print(f"Łącznie (50/50): {blend:.0f} $ vs kurs {PRICE} $ ({(blend/PRICE-1)*100:+.0f}%)")
    print("\nWrażliwość ceny ($) — WACC × wzrost końcowy (pozostałe jak baza):")
    gs = [-0.015, -0.0075, 0.0, 0.0075, 0.015]
    print("WACC \\ g | " + " | ".join(f"{g*100:.1f}%" for g in gs))
    for w in (0.065, 0.070, 0.075, 0.080, 0.085):
        print(f"{w*100:.1f}% | " + " | ".join(f"{value(**dict(BASE, wacc=w, g_term=g))['price']:.0f}" for g in gs))
    print("\nWrażliwość — marża EBITDA docelowa × capex % przychodów:")
    cs = [0.155, 0.165, 0.170, 0.175, 0.185]
    print("marża \\ capex | " + " | ".join(f"{c*100:.1f}%" for c in cs))
    for m in (0.390, 0.405, 0.415, 0.425, 0.435):
        print(f"{m*100:.1f}% | " + " | ".join(f"{value(**dict(BASE, margin_t=m, capex_pct_t=c))['price']:.0f}"
                                         for c in cs))
    mc = monte_carlo()
    q = np.percentile(mc, [5, 10, 25, 50, 75, 90, 95])
    print(f"\nMonte Carlo (20 000): percentyle 5/10/25/50/75/90/95: " + " / ".join(f"{x:.0f}" for x in q) + " $")
    print(f"wartość > kurs {PRICE}: {(mc > PRICE).mean()*100:.0f}%; > 250 $: {(mc > 250).mean()*100:.0f}%; "
          f"< 100 $: {(mc < 100).mean()*100:.0f}%; ≤ 0 (kapitał wymazany przez dług): {(mc <= 0).mean()*100:.1f}%")
