"""Niezależna weryfikacja obliczeń z docs/02 -> docs/10_weryfikacja.md (python calc/weryfikacja.py).

Ten sam projekt policzony INNĄ metodą niż w mechanika_drewno.py:
1. model 3D brył sztywnych na sprężynach (wózek X + brama, każde kółko i każda nakrętka osobno,
   geometria z CAD) zamiast wzorów b²K/h² – pokazuje pominięte człony i zależność od położenia frezu,
2. belka i szyny metodą elementów skończonych (Euler–Bernoulli, numpy) zamiast wzorów zamkniętych,
3. siła skrawania modelem grubości wióra (Kienzle) zamiast energii właściwej,
4. siła utknięcia silnika, prędkość krytyczna śrub,
5. Monte Carlo po niepewnych sztywnościach, tarciu i energii skrawania: P(mieści się w tolerancji).

Wynik nie jest pomiarem. Rozbieżność między metodami = miejsce, gdzie model jest wrażliwy na założenie.
"""
from __future__ import annotations

import contextlib
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import parametry as P  # noqa: E402
from calc import mechanika_drewno as M  # noqa: E402

B = P.B
OUT = ROOT / "docs" / "10_weryfikacja.md"

# ------------------------------------------------------------------ geometria z CAD (cad/model.py, cnc-beton/cad/model.py)
ZC = P.RAMIE_H                                    # oś belki nad końcem frezu (koniec frezu: Z = 0)
Y_TOR = -B.RURA_B / 2 - 10.0                      # oś toru 2080 (przednie czoło rury)
Y_NAKR_X = P.SRUBA_X_DY                           # śruba X za tylną ścianą rury
Y_FREZ = P.FREZ_Y_OD_BELKI                        # -127,65
RAIL_X = P.ROZSTAW_SZYN / 2
Z_KOLO_Y = (P.Z_SZYNA[0] - P.KOLO_OS_OD_SCIANKI, P.Z_SZYNA[1] + P.KOLO_OS_OD_SCIANKI)
X_SRUBA_Y = RAIL_X + B.KOLO_W / 2 + B.DYSTANS_KOLA + B.GRUBOSC_PLYTY + 28.0
Z_SRUBA_Y = B.Z_SRUBA_Y
X_POLE = P.POLE_X / 2                             # skrajne położenie frezu w polu (od środka)


def _wiersz(p, n):
    p, n = np.asarray(p, float), np.asarray(n, float)
    return np.concatenate([n, np.cross(p, n)])


def _k_jednej_strony(naped, os_):
    el, _ = M.elementy_napedu(naped, os_)
    return M.szereg([k for _, k in el])


def bryly_sztywne(F_dir, x_frez=0.0, naped="sruba", kolko_luz_wstepny=True, b_x=None, nakretka_x=None):
    """Ugięcie końca frezu [mm/N] od kółek i nakrętek (wózek X i brama jako bryły sztywne).

    12 stopni swobody: wózek X (u, θ) i brama (u, θ), punkt odniesienia = początek układu.
    Sprężyna między bryłą A i B w punkcie p o kierunku n: wiersz [n, p×n].
    """
    K, Kax = P.K_KOLKO_POM, P.K_KOLKO_OSIOWO
    b = P.BAZA_KOL_X if b_x is None else b_x
    s = P.ROZSTAW_RZEDOW_KOL_X
    kmat = np.zeros((12, 12))

    def dodaj(k, ja, jb=None):
        j = np.zeros(12)
        j[0:6] = ja
        if jb is not None:
            j[6:12] = -jb
        nonlocal kmat
        kmat += k * np.outer(j, j)

    def sprezyna_cg(p, n, k):          # wózek X (0..5) – brama (6..11)
        w = _wiersz(p, n)
        dodaj(k, w, w)

    def sprezyna_g(p, n, k):           # brama – podłoże
        j = np.zeros(12)
        j[6:12] = _wiersz(p, n)
        nonlocal kmat
        kmat += k * np.outer(j, j)

    zx = (ZC - s / 2, ZC + s / 2)
    for dx in (-b / 2, b / 2):
        for z in zx:
            p = (x_frez + dx, Y_TOR, z)
            sprezyna_cg(p, (0, 0, 1), K if kolko_luz_wstepny or z > ZC else 0.0)
            sprezyna_cg(p, (0, 1, 0), Kax)
    yn, zn = nakretka_x or (Y_NAKR_X, ZC)
    sprezyna_cg((x_frez, yn, zn), (1, 0, 0), _k_jednej_strony(naped, "X"))
    ky1 = _k_jednej_strony(naped, "Y")
    for sx in (-1, 1):
        for dy in (-P.BAZA_KOL_Y / 2, P.BAZA_KOL_Y / 2):
            for z in Z_KOLO_Y:
                p = (sx * RAIL_X, dy, z)
                sprezyna_g(p, (0, 0, 1), K)
                sprezyna_g(p, (1, 0, 0), Kax)
        sprezyna_g((sx * X_SRUBA_Y, 0.0, Z_SRUBA_Y), (0, 1, 0), ky1)
    tip = _wiersz((x_frez, Y_FREZ, 0.0), F_dir)
    f = np.zeros(12)
    f[0:6] = tip
    q = np.linalg.solve(kmat, f)
    return float(tip @ q[0:6])


def _elementy(os_, nazwy):
    el = M.lancuch(os_, M.WB, naped="sruba")
    return [(n, k) for n, k in el if any(n.startswith(x) for x in nazwy)]


# elementy łańcucha, które model brył zastępuje (reszta zostaje szeregowo bez zmian)
ZASTAPIONE = {
    "X": ("wózek X – pochylenie", "wózek X – obrót wokół pionu", "napęd X", "kółka wózków Y osiowo"),
    "Y": ("wózek X – przechył", "wózek X – kółka osiowo", "wózki Y – pochylenie", "napęd Y"),
    "Z": ("wózek X – kółka promieniowo", "wózek X – przechył od", "wózki Y – pochylenie od", "wózki Y – kółka promieniowo"),
}


def porownanie(x_frez=0.0, **kw):
    """Dla każdej osi: łańcuch z docs/02 vs łańcuch z członem brył sztywnych w miejscu wzorów."""
    wyn = {}
    for os_, kier in (("X", (1, 0, 0)), ("Y", (0, 1, 0)), ("Z", (0, 0, 1))):
        el = M.lancuch(os_, M.WB, naped="sruba")
        zast = [k for n, k in el if n.startswith(ZASTAPIONE[os_])]
        reszta = [k for n, k in el if not n.startswith(ZASTAPIONE[os_])]
        c_wzory = sum(1 / k for k in zast)
        c_bryly = bryly_sztywne(kier, x_frez=x_frez, **kw)
        c_reszta = sum(1 / k for k in reszta)
        F = M.WB.fz if os_ == "Z" else M.WB.fxy
        wyn[os_] = {"wzory": 1 / c_wzory, "bryly": 1 / c_bryly,
                    "d_docs": F * (c_wzory + c_reszta), "d_bryly": F * (c_bryly + c_reszta),
                    "c_reszta": c_reszta, "F": F}
    return wyn


def odchylenie_wozka_x(b=None):
    """Brakujący człon docs/02: obrót wózka X wokół pionu (Fx na ramieniu Y frez–nakrętka)."""
    b = P.BAZA_KOL_X if b is None else b
    ramie = abs(Y_FREZ - Y_NAKR_X)
    return P.K_KOLKO_OSIOWO * b**2 / ramie**2, ramie


# ------------------------------------------------------------------ 2. MES belki (Euler–Bernoulli)
def mes_belka(L, EI, n_el, sila_x, podpory, sprezyny=()):
    """Ugięcie pod siłą 1 N; podpory: położenia x (w=0); sprezyny: [(x, k)]."""
    n = n_el + 1
    le = L / n_el
    kmat = np.zeros((2 * n, 2 * n))
    ke = EI / le**3 * np.array([[12, 6 * le, -12, 6 * le], [6 * le, 4 * le**2, -6 * le, 2 * le**2],
                                [-12, -6 * le, 12, -6 * le], [6 * le, 2 * le**2, -6 * le, 4 * le**2]])
    for e in range(n_el):
        i = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        kmat[np.ix_(i, i)] += ke
    wezel = lambda x: int(round(x / le))  # noqa: E731
    for x, k in sprezyny:
        kmat[2 * wezel(x), 2 * wezel(x)] += k
    f = np.zeros(2 * n)
    f[2 * wezel(sila_x)] = 1.0
    wolne = [i for i in range(2 * n) if not (i % 2 == 0 and any(wezel(x) == i // 2 for x in podpory))]
    w = np.zeros(2 * n)
    w[wolne] = np.linalg.solve(kmat[np.ix_(wolne, wolne)], f[wolne])
    return w[2 * wezel(sila_x)]


def mes_szyna_max(L, EI, k_s, n_el=182):
    """Maks. po położeniu siły ugięcie szyny ze sprężystą podporą w środku (MES)."""
    xs = np.linspace(L / n_el, L - L / n_el, n_el - 1)
    return max(mes_belka(L, EI, n_el, x, (0.0, L), [(L / 2, k_s)] if k_s > 0 else []) for x in xs[::2])


def sprawdz_mes():
    L, EIb = P.BELKA_L, P.E_STAL * M.i_rury(P.RURA_B, P.RURA_H, P.RURA_T) + P.E_AL * 5.0 * P.P2040_I_MOCNA
    w = []
    d_mes = mes_belka(L, EIb, 100, L / 2, (0.0, L))
    w.append(("belka pionowo, siła w środku [mm/N]", L**3 / (48 * EIb), d_mes))
    Ls = P.PRZESTRZEN_PODPOR_Y
    k_bok, _, _ = M.k_podkladki_scinanie()
    for nazwa, EI, k in (("szyna Y bocznie, stopka środkowa", P.E_AL * P.P2040_I_SLABA, k_bok),
                         ("szyna Y pionowo, stopka środkowa", P.E_AL * P.P2040_I_MOCNA, M.k_podkladki_scisk()),
                         ("szyna Y pionowo, bez stopki", P.E_AL * P.P2040_I_MOCNA, 0.0)):
        w.append((nazwa + " [mm/N, maks.]", M.ugiecie_pod_sila_z_podpora(1.0, Ls, EI, k), mes_szyna_max(Ls, EI, k)))
    return w


# ------------------------------------------------------------------ 3. siła skrawania – model grubości wióra
def kienzle(w: M.Wariant, z=2, kc=None):
    """z ostrzy, szerokość ae = w.szer: Ft(φ) = kc·ap·fz·sinφ w kącie przyporu. Zwraca (średnia Ft, szczyt |F|, fz)."""
    kc = w.u * 1000.0 if kc is None else kc          # J/mm³ -> N/mm²
    fz = w.posuw / (w.obroty * z)
    ap = w.gleb
    phi = np.linspace(0, 2 * math.pi, 3601)
    fx = np.zeros_like(phi)
    fy = np.zeros_like(phi)
    ft_sum = np.zeros_like(phi)
    for i in range(z):
        ph = (phi + 2 * math.pi * i / z) % (2 * math.pi)
        # kąt przyporu przy szerokości ae: acos(1 − 2·ae/D); pełny rowek -> π
        kat = math.acos(max(-1.0, 1.0 - 2.0 * w.szer / w.d_narz))
        aktywne = ph < kat
        h = fz * np.sin(ph) * aktywne
        ft = kc * ap * h
        fr = w.k_r * ft
        fx += ft * np.cos(ph) + fr * np.sin(ph)
        fy += ft * np.sin(ph) - fr * np.cos(ph)
        ft_sum += ft
    return float(ft_sum.mean()), float(np.hypot(fx, fy).max()), fz


# ------------------------------------------------------------------ 4. silnik, śruby
def sila_utkniecia(frac):
    return 2 * math.pi * P.SILNIK_T_TRZYM * frac * P.SRUBA_SPRAWNOSC / (P.SRUBA_SKOK_XY * 1e-3)


def obroty_krytyczne(L, lam=math.pi):
    d = P.SRUBA_D_RDZEN
    EI = P.E_STAL * math.pi * d**4 / 64
    rhoA = 7.85e-9 * math.pi * d**2 / 4
    w = (lam / L) ** 2 * math.sqrt(EI / rhoA)
    return w * 60 / (2 * math.pi)


# ------------------------------------------------------------------ 5. Monte Carlo
NIEPEWNE = {   # nazwa: (min, max) – rozkład log-jednostajny; źródło zakresu w komentarzu docs/02/07
    "K_KOLKO_POM": (500.0, 2000.0),
    "K_KOLKO_OSIOWO": (500.0, 2000.0),
    "K_FREZARKA_BOK": (1000.0, 4000.0),
    "K_STOL_Z_BOK": (750.0, 3000.0),
    "K_NAKRETKA_POM": (300.0, 1200.0),
    "K_LOZYSKO_KP08": (1000.0, 4000.0),
    "K_FREZARKA_OS": (1500.0, 6000.0),
    "K_STEP_KAT": (30.0, 60.0),
}
TARCIE_ZAKRES = {"X": (2.0, 6.0), "Y": (4.0, 12.0)}


@contextlib.contextmanager
def parametry(**zm):
    stare = {k: getattr(P, k) for k in zm}
    for k, v in zm.items():
        setattr(P, k, v)
    try:
        yield
    finally:
        for k, v in stare.items():
            setattr(P, k, v)


LUZ_SPRZEGLO_PRZED = ("sprzęgło 5×8", 0.00, 0.03)   # założenie docs/02 przed v2


def jeden_przypadek(rng, wersja="po", w=None):
    """wersja: 'przed' = docs/02 przed poprawką, 'po' = po poprawce, 'U2' = po + podkładka falista KP08."""
    zm = {k: float(math.exp(rng.uniform(math.log(a), math.log(b)))) for k, (a, b) in NIEPEWNE.items()}
    u = float(math.exp(rng.uniform(*np.log(M.U_ZAKRES))))
    w = w or M.WB
    skala = u / w.u
    luz_mech = list(M.LUZ_MECH["sruba"])
    if wersja == "przed":
        luz_mech[2] = LUZ_SPRZEGLO_PRZED
    if wersja == "U2":
        luz_mech[1] = ("KP08 z podkładką falistą", 0.0, 0.005)
    with parametry(**zm):
        wyn = {}
        for os_ in "XYZ":
            el = M.lancuch(os_, w, naped="sruba")
            if wersja == "przed":
                el = [(n, k) for n, k in el if not n.startswith("wózek X – obrót wokół pionu")]
            c = sum(1 / k for _, k in el)
            F = (w.fz if os_ == "Z" else w.fxy) * skala
            wyn["d" + os_] = F * c
        for os_ in "XY":
            k = M.k_napedu("sruba", os_)
            t = rng.uniform(*TARCIE_ZAKRES[os_])
            mech = sum(rng.uniform(a, b) for _, a, b in luz_mech)
            wyn["luz" + os_] = 2 * t / k + mech
            wyn["tarcie" + os_] = t
        wyn.update(zm)
        wyn["u"] = u
    return wyn


def monte_carlo(n=3000, seed=1, **kw):
    rng = np.random.default_rng(seed)
    p = [jeden_przypadek(rng, **kw) for _ in range(n)]
    arr = {k: np.array([x[k] for x in p]) for k in p[0]}
    ok_xy = np.ones(n, bool)
    for os_ in "XY":
        ok_xy &= (arr["d" + os_] + arr["luz" + os_] / 2 <= P.TOL_XY) & (arr["luz" + os_] <= P.TOL_LUZ)
    arr["ok_xy"] = ok_xy
    ok_z = arr["dZ"] <= P.TOL_Z
    return arr, float(ok_xy.mean()), float((ok_xy & ok_z).mean())


def wrazliwosc(arr):
    """Korelacja rang (Spearman) parametru z wynikiem max(X, Y) ugięcie + ½ luzu."""
    wynik = np.maximum(arr["dX"] + arr["luzX"] / 2, arr["dY"] + arr["luzY"] / 2)
    rank = lambda v: np.argsort(np.argsort(v))  # noqa: E731
    r = {}
    for k in list(NIEPEWNE) + ["u", "tarcieX", "tarcieY"]:
        r[k] = float(np.corrcoef(rank(arr[k]), rank(wynik))[0, 1])
    return sorted(r.items(), key=lambda kv: -abs(kv[1]))


# ------------------------------------------------------------------ 6. ulepszenia – policzone na łańcuchu
def _ocena_z(zm=None, luz=None, w=None):
    stary = dict(M.LUZ_MECH)
    if luz:
        M.LUZ_MECH["sruba"] = luz
    try:
        with parametry(**(zm or {})):
            return M.ocena("sruba", None, w=w or M.WB)
    finally:
        M.LUZ_MECH.clear()
        M.LUZ_MECH.update(stary)


def ulepszenia():
    import dataclasses
    luz_u2 = [M.LUZ_MECH["sruba"][0], ("KP08 z podkładką falistą", 0.0, 0.005), M.LUZ_MECH["sruba"][2]]
    wb12 = dataclasses.replace(M.WB, posuw=1200.0)
    wb15 = dataclasses.replace(M.WB, wysieg=15.0)
    U = [
        ("—", "stan po poprawce (rekomendacja)", {}, None, None, "0", "—"),
        ("U2", "podkładka falista 8 mm przy KP08 X i Y (napięcie wstępne łożyska)", {}, luz_u2, None,
         "~5 (szac.)", "P-3"),
        ("U3", "frez krócej z tulejki: wysięg 20 → 15 mm", {}, None, wb15, "0", "T-3d"),
        ("U4", "frezarka bliżej belki o 10 mm (dystans uchwytu 15 → 5, jeśli osłona mija stół Z)",
         {"FREZ_Y_OD_BELKI": P.FREZ_Y_OD_BELKI + 10.0}, None, None, "0", "CAD + T-3d"),
        ("U5", "CAM wariantu B: 1200 zamiast 1500 mm/min (siła −20 %)", {}, None, wb12, "0", "—"),
        ("U6", "wszystkie kółka V sztywniejsze (K i Kax ×2, np. poliwęglan / stal zamiast POM)",
         {"K_KOLKO_POM": 2 * P.K_KOLKO_POM, "K_KOLKO_OSIOWO": 2 * P.K_KOLKO_OSIOWO}, None, None, "~25 (szac.)", "P-5, P-6"),
    ]
    out = []
    for kod, opis, zm, luz, w, koszt, pomiar in U:
        o = _ocena_z(zm, luz, w)
        ww = w or M.WB
        out.append({"kod": kod, "opis": opis, "dx": o["dx"], "dy": o["dy"], "luz": o["luz_x"]["suma_max"],
                    "f_dop": o["f_dop"], "zapas": o["f_dop"] / ww.fxy - 1, "koszt": koszt, "pomiar": pomiar})
    return out


# ------------------------------------------------------------------ raport
def f(x, n=3):
    return f"{x:.{n}f}".replace(".", ",")


def raport():
    L = []
    a = L.append
    a("# 10. Niezależna weryfikacja obliczeń (generowane: `python calc/weryfikacja.py`)\n")
    a("Te same założenia co docs/02, **inna metoda**. Nic tu nie jest pomiarem. Gdzie metody się różnią,")
    a("rozstrzyga pomiar z docs/06/07 – tabela na końcu mówi który.\n")

    # 1. bryły sztywne
    a("## 1. Model 3D brył sztywnych zamiast wzorów b²K/h²\n")
    a("Wózek X i brama jako bryły sztywne, **każde kółko** (promieniowo K, osiowo Kax) i **każda nakrętka**")
    a("jako osobna sprężyna w położeniu z CAD (tor 2080 na przednim czole rury, śruba X 30,7 mm za osią")
    a(f"belki, śruby Y na wysokości {f(Z_SRUBA_Y, 0)} mm, kółka Y na Z {f(Z_KOLO_Y[0], 1)}/{f(Z_KOLO_Y[1], 1)}).")
    a("Macierz sztywności 12×12, rozwiązanie numpy. Belka, szyny, podkładki, frez, frezarka i stół Z – jak w docs/02.\n")
    a("| oś | położenie frezu X | elementy zastąpione: docs/02 [N/mm] | model brył [N/mm] | ugięcie końca frezu docs/02 [mm] | model brył [mm] |")
    a("|---|---:|---:|---:|---:|---:|")
    por = {}
    for xf, opis in ((0.0, "środek"), (X_POLE, f"brzeg pola (+{X_POLE:g})")):
        por[xf] = porownanie(xf)
        for os_ in "XYZ":
            r = por[xf][os_]
            a(f"| {os_} | {opis} | {f(r['wzory'], 0)} | {f(r['bryly'], 0)} | {f(r['d_docs'])} | **{f(r['d_bryly'])}** |")
    kyaw, ramie = odchylenie_wozka_x()
    a("")
    a(f"**Rozbieżność 1 – oś X (błąd w docs/02, poprawiony):** siła Fx działa na końcu frezu {f(ramie, 1)} mm przed")
    a("nakrętką X (frez przed belką, śruba za rurą). Moment Fx·ramię obraca wózek X **wokół pionu**; trzymają go tylko")
    a(f"kółka osiowo na bazie {P.BAZA_KOL_X:g} mm: k = Kax·b²/ramię² = **{f(kyaw, 0)} N/mm**. Tego członu nie było w łańcuchu X")
    a("(był tylko obrót wokół Y – „pochylenie”). Od tej wersji `lancuch('X')` go zawiera – docs/02 przeliczone.\n")
    a("**Rozbieżność 2 – oś Y (docs/02 zachowawcze):** wzór liczy pochylenie wózków Y z ramieniem h = 147 mm i")
    a(f"jednym wózkiem; w CAD śruba Y jest na wysokości {f(Z_SRUBA_Y, 0)} mm, blisko końca frezu, a pracują dwa wózki –")
    a("model brył daje dużo sztywniej. Zostawiam zapas w docs/02 (pomiar P-4/T-3d dla Y rozstrzygnie).\n")
    a("**Rozbieżność 3 – położenie frezu:** docs/02 dzieli siłę Y po równo na dwie śruby. Na brzegu pola bliższa śruba")
    a(f"bierze więcej, brama skręca się wokół pionu: ugięcie Y {f(por[0.0]['Y']['d_bryly'])} → "
      f"{f(por[X_POLE]['Y']['d_bryly'])} mm (+{100 * (por[X_POLE]['Y']['d_bryly'] / por[0.0]['Y']['d_bryly'] - 1):.0f} %) –")
    a("mieści się w zapasie, który daje rozbieżność 2.\n")

    # 2. MES
    a("## 2. Belka i szyny – MES zamiast wzorów\n")
    a("| przypadek | wzór docs/02 | MES (numpy) | różnica |")
    a("|---|---:|---:|---:|")
    for nazwa, wz, me in sprawdz_mes():
        a(f"| {nazwa} | {wz:.3e} | {me:.3e} | {100 * (me / wz - 1):+.1f} % |")
    a("")

    # 3. siły
    a("## 3. Siła skrawania – model grubości wióra (Kienzle) zamiast energii\n")
    a("2 ostrza, Ft = kc·ap·fz·sin φ w kącie przyporu acos(1 − 2·ae/D), Fr = Ft (k_r = 1), kc = u (J/mm³ = N/mm²).")
    a("Siła średnia musi się zgadzać z modelem energii (ta sama fizyka – kontrola kodu), różni się **szczyt**:")
    a("docs/02 przyjmuje współczynnik szczytowy 2,5 dla każdego wariantu.\n")
    a("| wariant | fz [mm/ostrze] | Ft średnia: energia / Kienzle [N] | szczyt |F|: docs/02 / Kienzle [N] |")
    a("|---|---:|---:|---:|")
    for w in M.WARIANTY:
        ft_sr, szczyt, fz = kienzle(w)
        ft_en = w.moc / w.vc
        a(f"| {w.nazwa} | {f(fz, 4)} | {f(ft_en, 2)} / {f(ft_sr, 2)} | {f(w.fxy, 1)} / {f(szczyt, 1)} |")
    a("")
    a("")
    a("- **B, C (pełny rowek):** szczyt z geometrii ostrzy ~1,6× mniejszy niż w docs/02 – docs/02 zachowawcze.")
    a("- **A (napis, wąski przypór):** ostrze pracuje krótko, szczyt jest ~6× średniej, a nie 2,5× – docs/02 **zaniża**")
    a("  szczyt A ~1,9×. Skutek mały: 4 N zamiast 2,2 N to ugięcie X ~0,04 mm, nadal głęboko w tolerancji.\n")
    a("Uwaga: dla bardzo cienkiego wióra (fz ≈ 0,03 mm) kc drewna rośnie (efekt skali) – dlatego zakres u 0,05–0,20")
    a("w Monte Carlo, a nie jedna wartość. Pomiar T-4 (watomierz) zamienia to na liczbę.\n")

    # 4. silnik i śruby
    a("## 4. Silnik i śruby\n")
    a("| sprawdzenie | wynik | wniosek |")
    a("|---|---|---|")
    for frac in (0.26, 0.50, 0.70):
        a(f"| siła utknięcia F = 2π·T·I/Inom·η/p, prąd {100 * frac:.0f} % | {f(sila_utkniecia(frac), 0)} N | zgodne z P-2 w docs/06 |")
    for nazwa, Ls in (("X", P.SRUBA_X_L), ("Y", P.SRUBA_Y_L)):
        n = obroty_krytyczne(Ls)
        a(f"| prędkość krytyczna śruby {nazwa} ({Ls:.0f} mm, podparcie–podparcie) | {f(n, 0)} obr/min = "
          f"{f(0.8 * n * P.SRUBA_SKOK_XY, 0)} mm/min przy 80 % | `$110/$111` ≤ 3000 mm/min bezpieczne |")
    a("")

    # 5. MC
    arr, p_xy, p_all = monte_carlo()
    _, p_xy_s, p_all_s = monte_carlo(wersja="przed")
    _, p_xy_b, p_all_b = monte_carlo(wersja="U2")
    a("## 5. Monte Carlo – czy się sprawdza przy niepewnych założeniach\n")
    a(f"{len(arr['dX'])} losowań, rozkład log-jednostajny w zakresach:\n")
    a("| parametr | zakres | nominał docs/02 |")
    a("|---|---|---:|")
    for k, (lo, hi) in NIEPEWNE.items():
        a(f"| `{k}` | {lo:g} – {hi:g} | {getattr(P, k):g} |")
    a(f"| energia skrawania u [J/mm³] | {M.U_ZAKRES[0]:g} – {M.U_ZAKRES[1]:g} | {M.WB.u:g} |")
    a(f"| tarcie X / Y [N] | {TARCIE_ZAKRES['X'][0]:g}–{TARCIE_ZAKRES['X'][1]:g} / {TARCIE_ZAKRES['Y'][0]:g}–{TARCIE_ZAKRES['Y'][1]:g} | 3 / 6 |")
    a("| luz mechaniczny | jednostajnie w zakresach katalogowych | |\n")
    a("Kryterium (jak docs/02): ugięcie + ½ luzu ≤ 0,20 mm i luz ≤ 0,10 mm w X i Y; Z ≤ 0,10 mm. Wariant B (frez 1/4\").\n")
    a("| wielkość | P5 | mediana | P95 |")
    a("|---|---:|---:|---:|")
    for k, opis in (("dX", "ugięcie X [mm]"), ("dY", "ugięcie Y [mm]"), ("dZ", "ugięcie Z [mm]"),
                    ("luzX", "luz X [mm]"), ("luzY", "luz Y [mm]")):
        p5, p50, p95 = np.percentile(arr[k], [5, 50, 95])
        a(f"| {opis} | {f(p5)} | {f(p50)} | {f(p95)} |")
    a("")
    a("| model | P(XY w tolerancji) | P(XY i Z) |")
    a("|---|---:|---:|")
    a(f"| docs/02 v1 (bez obrotu wózka X wokół pionu, luz sprzęgła 0–0,03) | {100 * p_xy_s:.0f} % | {100 * p_all_s:.0f} % |")
    a(f"| **docs/02 po poprawce** | **{100 * p_xy:.0f} %** | **{100 * p_all:.0f} %** |")
    a(f"| po poprawce + U2 (podkładka falista przy KP08) | {100 * p_xy_b:.0f} % | {100 * p_all_b:.0f} % |")
    _, p_a, p_a_all = monte_carlo(w=M.WARIANTY[0])
    a(f"| po poprawce, **wariant A (napisy V-bitem – zastosowanie główne)** | **{100 * p_a:.0f} %** | {100 * p_a_all:.0f} % |")
    a("")
    a("Co decyduje (korelacja rang parametru z „ugięcie + ½ luzu”, wariant B):\n")
    a("| parametr | korelacja |")
    a("|---|---:|")
    for k, r in wrazliwosc(arr)[:6]:
        a(f"| `{k}` | {f(r, 2)} |")
    a("")
    a("**Wniosek:** nominał mieści się, ale o wyniku wariantu B decyduje prawie wyłącznie **energia skrawania u**")
    a("(gatunek drewna, ostrość frezu) – nie konstrukcja. Przy u > ~0,10 J/mm³ wariant B przy 1500 mm/min wychodzi")
    a("poza tolerancję; trzeba zwolnić posuw. To jest dokładnie zadanie dla nadzoru pracy (docs/11): zmierzona moc")
    a("frezarki → siła → posuw ograniczony tak, by siła ≤ F_dop. Napisy (A) mieszczą się prawie zawsze; brakujące")
    a("procenty to luz przy tarciu wózka > ~5 N (pomiar P-1).\n")

    # 7. ulepszenia
    a("## 6. Co bym poprawił – policzone na tym samym łańcuchu\n")
    a("F_dop = największa siła Fxy, przy której ugięcie + ½ luzu ≤ 0,20 mm (słabsza oś). Zapas = F_dop / siła wariantu − 1.\n")
    a("| kod | zmiana | ugięcie X / Y [mm] | luz maks. [mm] | F_dop [N] | zapas | koszt [USD] | sprawdza |")
    a("|---|---|---:|---:|---:|---:|---|---|")
    ul = ulepszenia()
    for u in ul:
        a(f"| {u['kod']} | {u['opis']} | {f(u['dx'])} / {f(u['dy'])} | {f(u['luz'])} | {f(u['f_dop'], 1)} | "
          f"{100 * u['zapas']:+.0f} % | {u['koszt']} | {u['pomiar']} |")
    a("")
    a("Odrzucone po przeliczeniu: **śruba X nad torem** (krótsze ramię obrotu wokół pionu) – model brył:")
    c0 = bryly_sztywne((1, 0, 0))
    c1 = bryly_sztywne((1, 0, 0), nakretka_x=(Y_TOR, ZC + 75.0))
    a(f"podatność kółek i nakrętki w X {f(c0 * 1e3, 2)} → {f(c1 * 1e3, 2)} µm/N – gorzej, bo rośnie ramię pochylenia")
    a("(śruba musiałaby iść ponad górnymi kółkami). **Szersza baza kółek X** – ogranicza ją długość toru 620 mm")
    a("(kółko w skrajnym położeniu 302 < 310 mm, docs/01); wymagałaby nowej belki.\n")
    a("Rekomendacja: **U5 od razu** (ustawienie CAM, 0 USD); U2 gdy P-3 da luz > 0,08 mm; U6 dopiero gdy")
    a("P-5/P-5b/P-6 wyjdą poniżej przewidywań; U4 tylko po sprawdzeniu kolizji osłony w CAD. Największy efekt bez kosztu daje")
    a("posuw dopasowany do drewna – automatycznie przez nadzór (docs/11, reguła mocy).\n")

    # podsumowanie
    a("## 7. Wniosek\n")
    a("| co | wynik weryfikacji | co rozstrzyga |")
    a("|---|---|---|")
    a("| siły A/B/C | średnia zgodna; szczyt B/C w docs/02 zawyżony ~1,6× (zapas), A zaniżony ~1,9× (bez skutku) | T-4 |")
    a("| belka, szyny (wzory) | MES zgodny co do ułamka procenta | — |")
    a("| łańcuch X | **brakowało obrotu wózka X wokół pionu – poprawione**, ugięcie X rośnie | P-5, P-6 + nowy P-5b (docs/06) |")
    a("| łańcuch Y | docs/02 zachowawcze (ramię i jeden wózek Y) | T-3d |")
    a("| siła utknięcia, prędkość krytyczna | zgodne / duży zapas | P-2 |")
    a("| luz sprzęgła | NS6 to sprzęgło nacinane spiralnie (bez luzu) – założenie 0–0,03 zmienione na 0–0,01 | P-3 |")
    a(f"| całość | nominał mieści się z zapasem {100 * ul[0]['zapas']:.0f} % (B); P(B w tolerancji) {100 * p_xy:.0f} % – "
      f"decyduje u drewna; A {100 * p_a:.0f} % | T-4, P-1 |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    OUT.write_text(raport(), encoding="utf-8")
    print(f"zapisano {OUT.relative_to(ROOT)}")
