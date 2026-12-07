"""Eksport modelu CadQuery do testu kolizji w Blenderze (cad/blender/kolizje.py).

Uruchom (Python z cadquery):  python cad/blender/eksport.py beton|drewno  [--krok 5]

Co robi:
1. Składa maszynę w położeniu odniesienia H i w H przesuniętym o Δ w X, Y, Z (funkcja `zloz` projektu)
   i z tego ustala, jak każda część porusza się z osiami (rama stoi, brama jedzie w Y, wózek X w X i Y,
   część Z w X, Y i Z). Nic nie jest wpisane ręcznie – kinematyka wynika z modelu.
2. Sprawdza tę kinematykę w położeniach próbnych (skrajne XYZ, wszystkie wysokości z trajektorii i losowe
   klatki): przewidziany gabaryt i objętość części muszą się zgadzać z modelem złożonym od nowa.
   Część, której kształt zależy od Z (np. osłona ze szczotką oparta o posadzkę), dostaje osobną siatkę
   dla każdej wysokości z trajektorii.
3. Tessellacja (tolerancja cięciwy 0,05 mm) -> siatki.npz + manifest.json: części, kolory, kinematyka,
   pary pomijane (styk z założenia – te same reguły co cad/model.py), trajektoria (klatki).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
import time
from pathlib import Path

import numpy as np

TU = Path(__file__).resolve().parent
BETON = TU.parents[1]
REPO = BETON.parent
DELTA = 7.3          # mm – przesunięcie do różnicowania kinematyki (nieokrągłe, żeby nic się nie pokryło)
TOL_CIECIWY = 0.05   # mm
TOL_KATA = 0.15      # rad


def _laduj(sciezka: Path, nazwa: str):
    spec = importlib.util.spec_from_file_location(nazwa, sciezka)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nazwa] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ trajektoria
def _odcinek(a, b, krok):
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = max(1, int(np.ceil(np.linalg.norm(b - a) / krok)))
    return [tuple(a + (b - a) * i / n) for i in range(n)] + [tuple(b)]


def _prostokat(x, y, krok):
    rogi = [(x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1]), (x[0], y[0])]
    out = []
    for p, q in zip(rogi, rogi[1:]):
        out += _odcinek(p, q, krok)[:-1]
    return out + [rogi[-1]]


def trajektoria(okno_x, okno_y, z_dol, z_gora, sonda_x, sonda_y, z_sonda, krok, t=None, skrajne=(), kontrola=(),
                x_grawer=None, sonda_okno=None, z_sonda_okno=None, dotyk=None):
    """Lista klatek: dict(odc, tx, ty, tz, sonda, t, oczekiwana). Kolejność = animacja w Blenderze.

    x_grawer: zakres X frezu z Z dół (pole graweru ± margines; domyślnie całe okno). Pas okna poza nim frez
    przejeżdża tylko przy skanie sondą – stoją tam akcesoria pomiarowe niższe niż frez przy dotyku sondy.
    sonda_okno, z_sonda_okno: obwód całego okna z sondą rozłożoną na wysokości przejazdu nad akcesoriami.
    dotyk: Z frezu przy dotyku stopki sondy (np. stopka na posadzce); None = bez klatek dotyku."""
    K = []
    xg = okno_x if x_grawer is None else x_grawer

    def dodaj(odc, pkt, tz, sonda=False, ocz=False, konstr=None):
        for x, y in pkt:
            K.append(dict(odc=odc, tx=round(x, 3), ty=round(y, 3), tz=round(tz, 3), sonda=sonda, t=t, oczekiwana=ocz,
                          konstr=konstr))

    pre = f"t={t:g} mm: " if t is not None else ""
    dodaj(pre + ("obwód okna frezu, Z dół" if x_grawer is None else "obwód pola graweru, Z dół"),
          _prostokat(xg, okno_y, krok), z_dol)
    dodaj(pre + "obwód okna frezu, Z góra", _prostokat(okno_x, okno_y, krok), z_gora)
    for y in np.linspace(*okno_y, 5):
        dodaj(pre + "raster wzdłuż X, Z dół", _odcinek((xg[0], y), (xg[1], y), 4 * krok), z_dol)
    for x in np.linspace(*xg, 5):
        dodaj(pre + "raster wzdłuż Y, Z dół", _odcinek((x, okno_y[0]), (x, okno_y[1]), 4 * krok), z_dol)
    for x, y in [(xg[i], okno_y[j]) for i in (0, 1) for j in (0, 1)] + [(np.mean(xg), np.mean(okno_y))]:
        for z in _odcinek((z_dol, 0), (z_gora, 0), 2.0):
            K.append(dict(odc=pre + "ruch Z w narożnikach i środku", tx=round(x, 3), ty=round(y, 3), tz=round(z[0], 3),
                          sonda=False, t=t, oczekiwana=False, konstr=None))
    dodaj(pre + "sonda rozłożona – obwód pola sondowania", _prostokat(sonda_x, sonda_y, krok), z_sonda, sonda=True)
    if dotyk is not None:
        dodaj(pre + "sonda rozłożona – obwód pola sondowania, dotyk stopki",
              _prostokat(sonda_x, sonda_y, krok), dotyk, sonda=True)
    if sonda_okno is not None:
        dodaj(pre + "sonda rozłożona – obwód okna, przejazd nad akcesoriami", _prostokat(sonda_okno, okno_y, krok),
              z_sonda_okno, sonda=True)
    for (opis, x, y, z, s) in skrajne:
        dodaj(pre + f"położenia skrajne z cad/model.py ({opis})", [(x, y)], z, sonda=s)
    for (opis, x, y, z, s, *konstr) in kontrola:
        dodaj(pre + f"kontrola detektora: {opis}", [(x, y)], z, sonda=s, ocz=True, konstr=(konstr or [None])[0])
    return K


# ------------------------------------------------------------------ projekty
# Części giętkie (ogniwa prowadników kablowych): kształt zależy od położenia osi, więc ruch sztywny ze współczynników
# kinematyki ich nie opisuje. Kolizje ogniw: cad/model.py (położenia skrajne) i cad/szczegoly.py (odniesienie + 8).
GIETKIE = ("_ogniwa",)


def _strefy_beton(M):
    """Zakresy X w układzie ramy: frez z Z dół (pole graweru ± MARGINES) i frez przy siatce sondowania
    (sonda nad polem ± MARGINES). Pas −X okna jest tylko dla skanu – stoi tam niski czujnik długości,
    pas +X tylko dla sondy – podkładka i wzorzec (geometria.py, akcesoria pomiarowe)."""
    P = M.P
    x0, _ = M.g54_zero()
    xg = (max(M.X_OKNO[0], x0 - P.MARGINES), min(M.X_OKNO[1], x0 + P.POLE_X + P.MARGINES))
    sx = (max(M.X_OKNO[0], x0 - P.MARGINES - P.SONDA_DX), min(M.X_OKNO[1] - 1, x0 + P.POLE_X + P.MARGINES - P.SONDA_DX))
    return xg, sx


def projekt_beton(krok):
    M = _laduj(BETON / "cad" / "model.py", "model_beton")
    P = M.P
    xo, yo = M.X_OKNO, M.Y_OKNO
    skr = [(o, x, y, z, s) for (o, x, y, z, s) in M.polozenia_skrajne()]
    kontrola = [("Y o 40 mm za oknem (przód)", 0.0, yo[0] - 40, -3.0, False),
                ("Y o 40 mm za oknem (tył)", 0.0, yo[1] + 40, -3.0, False),
                ("Z 30 mm pod posadzką", 0.0, float(np.mean(yo)), -30.0, False),
                ("śruba Y 985 mm z dawnej listy cięcia (docs/08 przed poprawką)", 0.0, float(np.mean(yo)), 20.0, False,
                 "sruba_Y_985")]
    xg, sx = _strefy_beton(M)
    K = trajektoria(xo, yo, -3.0, 60.0, sx, yo, M.Z_PRZEJAZD_SONDY, krok, skrajne=skr, kontrola=kontrola,
                    x_grawer=xg, sonda_okno=(xo[0], xo[1] - 1), z_sonda_okno=M.Z_PRZEJAZD_AKCESORIA,
                    dotyk=M.Z_FREZU_PRZY_DOTYKU_SONDY)

    def sruba_985():
        stare = M.SRUBA_Y_KONIEC_PRZOD
        M.SRUBA_Y_KONIEC_PRZOD = M.SRUBA_Y_KONIEC_TYL - 985.0
        return lambda: setattr(M, "SRUBA_Y_KONIEC_PRZOD", stare)

    def zloz(k):               # ogniwa prowadników zmieniają kształt z ruchem – sprawdza je cad/model.py (analiza_par)
        return [c for c in M.zloz(k["tx"], k["ty"], k["tz"], k["sonda"]) if not c.nazwa.endswith(GIETKIE)]

    def pomin(a, b):            # para nieruchoma – sprawdza B-rep cad/model.py (analiza_par, statyczne)
        return a.grupa == b.grupa == "rama"

    def styk(a, b):             # jawna lista styków z maks. zagłębieniem (cad/model.py STYKI, przegląd W2)
        v = M._w_liscie(a.nazwa, b.nazwa, M.STYKI)
        return None if v is None else v[0]

    return dict(nazwa="cnc-beton", M=M, zloz=zloz, pomin=pomin, styk=styk, luzy=M.LUZY_PONIZEJ_MIN, w_liscie=M._w_liscie, klatki=K, kolory=M.KOLORY,
                konstr={"sruba_Y_985": sruba_985},
                widoki=[dict(nazwa="kp08_y_max", opis="łożysko KP08 i płyta wózka Y przy Y max po poprawce KP08_DY",
                             tx=xo[1], ty=yo[1], tz=-3.0, t=None, sonda=False,
                             czesci=["lozysko_KP08_+1+1", "plyta_wozka_Y_R"])],
                pod_posadzka_wolno=("frez", "sonda", "posadzka", "kotwa_wkret"), wyjscie=BETON / "cad" / "out",
                h=(0.0, float(np.mean(yo))), okno=dict(x=xo, y=yo, z=(-3.0, 60.0)), P=P)


def projekt_drewno(krok):
    M = _laduj(REPO / "cnc-drewno" / "cad" / "model.py", "model_drewno")
    MB, P = M.MB, M.P
    xo, yo = MB.X_OKNO, MB.Y_OKNO
    x0, y0 = M.g54_zero()
    K = []
    for t in (0.0, 19.0, 40.0):
        skr = [(o, x, y, z, s) for (o, x, y, z, s, tt) in M.polozenia((t,))]
        kontrola = [("Y o 40 mm za oknem (przód)", 0.0, yo[0] - 40, t - 1.0, False),
                    ("Y o 40 mm za oknem (tył)", 0.0, yo[1] + 40, t - 1.0, False),
                    ("śruba Y 985 mm z dawnej listy cięcia (przed poprawką)", 0.0, float(np.mean(yo)), t + 20.0, False,
                     "sruba_Y_985")] if t == 19.0 else []
        sx = (x0 - 10 - P.SONDA_DX, x0 + 410 - P.SONDA_DX)
        sy = (y0 - 10, y0 + 610)
        K += trajektoria(xo, yo, t - 1.0, t + 35.0, sx, sy, t + 20.0, krok, t=t, skrajne=skr, kontrola=kontrola,
                         dotyk=t - P.SONDA_DZ_NOM)

    def zloz(k):
        return M.zloz(k["tx"], k["ty"], k["tz"], k["sonda"]) + (M.material(k["t"]) if k["t"] else [])

    def sruba_985():
        stare = MB.SRUBA_Y_KONIEC_PRZOD
        MB.SRUBA_Y_KONIEC_PRZOD = MB.SRUBA_Y_KONIEC_TYL - 985.0
        return lambda: setattr(MB, "SRUBA_Y_KONIEC_PRZOD", stare)

    def pomin(a, b):
        return a.grupa in ("rama", "material") and b.grupa in ("rama", "material")

    def styk(a, b):
        v = MB._w_liscie(a.nazwa, b.nazwa, M.STYKI)
        return None if v is None else v[0]

    return dict(nazwa="cnc-drewno", M=M, zloz=zloz, pomin=pomin, styk=styk, luzy=M.LUZY_PONIZEJ_MIN, w_liscie=MB._w_liscie, klatki=K, kolory=M.KOLORY,
                konstr={"sruba_Y_985": sruba_985},
                widoki=[dict(nazwa="stopka_srodkowa", opis="stopka środkowa pod szyną Y po poprawce – frez X +240, Y 0, "
                             "rama na materiale (t = 0)", tx=xo[1], ty=0.0, tz=-1.0, t=0.0, sonda=False,
                             czesci=["sonda_schowana", "wspornik_stopki_+1", "stopka_srodkowa_+1", "oslona_odciag"])],
                pod_posadzka_wolno=("frez", "sonda"), wyjscie=REPO / "cnc-drewno" / "cad" / "out",
                h=(0.0, float(np.mean(yo))), okno=dict(x=xo, y=yo, z=(-1.0, 75.0)), P=P)


def _projekt_1do1(nazwa, krok):
    """Model szczegółowy (cad/szczegoly.py): śruby, nakrętki, krańcówki, skrzynka. Bez przewodów (giętkie).
    Trajektoria skrócona (model 1:1 składa się ~13 s): obwód okna przy Z dół / Z góra, rastry co 4 kroki, ruch Z
    co 10 mm aż do bazowania Z (Z_BAZA – wyżej niż w modelu uproszczonym), położenia bazowania X/Y/Z."""
    if str(TU.parent) not in sys.path:
        sys.path.insert(0, str(TU.parent))
    import szczegoly as S
    pr = S.Projekt(nazwa)
    M, MB = pr.M, pr.MB
    xo, yo = MB.X_OKNO, MB.Y_OKNO
    t = None if nazwa == "beton" else 19.0
    z0 = -3.0 if nazwa == "beton" else t - 1.0
    zg = 60.0 if nazwa == "beton" else t + 35.0
    K = []

    def dodaj(odc, pkt, tz, oczekiwana=False, sonda=False):
        for x, y in pkt:
            K.append(dict(odc=odc, tx=round(x, 3), ty=round(y, 3), tz=round(tz, 3), sonda=sonda, t=t,
                          oczekiwana=oczekiwana, konstr=None))
    xg = xo
    if nazwa == "beton":
        # akcesoria pomiarowe stoją w pasach okna poza polem graweru – frez z Z dół tylko w polu ± margines
        xg, sx = _strefy_beton(M)
        dodaj("obwód pola graweru, Z dół", _prostokat(xg, yo, 2 * krok), z0)
    else:
        dodaj("obwód okna frezu, Z dół", _prostokat(xo, yo, 2 * krok), z0)
    dodaj("obwód okna frezu, Z góra", _prostokat(xo, yo, 2 * krok), zg)
    if nazwa == "beton":
        # sonda rozłożona w pracy: przejazd (stopka 5 mm nad posadzką) i dotyk (stopka na posadzce, frez Z 15)
        # nad polem sondowania, przejazd nad podkładką i wzorcem na Z_PRZEJAZD_AKCESORIA przez całe okno
        dodaj("sonda rozłożona – obwód pola sondowania, przejazd", _prostokat(sx, yo, 2 * krok), M.Z_PRZEJAZD_SONDY,
              sonda=True)
        dodaj("sonda rozłożona – obwód pola sondowania, dotyk", _prostokat(sx, yo, 2 * krok),
              M.Z_FREZU_PRZY_DOTYKU_SONDY, sonda=True)
        dodaj("sonda rozłożona – obwód okna, przejazd nad akcesoriami", _prostokat((xo[0], xo[1] - 1), yo, 2 * krok),
              M.Z_PRZEJAZD_AKCESORIA, sonda=True)
    for y in np.linspace(*yo, 3):
        dodaj("raster wzdłuż X, Z dół", _odcinek((xg[0], y), (xg[1], y), 8 * krok), z0)
    for x, y in [(xo[i], yo[j]) for i in (0, 1) for j in (0, 1)]:
        for z in np.arange(z0, MB.Z_BAZA + 0.01, 10.0):
            dodaj("ruch Z w narożnikach do bazowania Z", [(x, y)], float(z))
        dodaj("ruch Z w narożnikach do bazowania Z", [(x, y)], MB.Z_BAZA)
    dodaj("bazowanie (X max, Y max, Z_BAZA)", [(xo[1], yo[1])], MB.Z_BAZA)
    # klatka kontrolna detektora: brama 40 mm za oknem (tył) – płyta wózka Y musi wjechać w KP08 / poprzeczkę
    dodaj("kontrola detektora: Y o 40 mm za oknem (tył)", [(0.0, yo[1] + 40.0)], zg, oczekiwana=True)
    D = S.Detalizator(pr)

    def zloz(k):               # bez ogniw prowadników (giętkie) – sprawdza je cad/szczegoly.py w 9 położeniach
        det = [d for d in D.detal(M.zloz(k["tx"], k["ty"], k["tz"], k["sonda"]), elektronika=True)
               if not d.nazwa.endswith(GIETKIE)]
        if nazwa != "beton" and k["t"]:
            det += [S.Detal(c.nazwa, c.bryla, c.grupa, "drewno", "", "materiał") for c in M.material(k["t"])]
        return det

    # styk zamierzony: rolka krańcówki ↔ jej cel (S.test_krancowek: brak styku w bazie, styk po 3 mm – w ruchu do
    # bazy dźwignia może się ugiąć o ≤ 3 mm), osłona ↔ jej szczotka (jedna część kupna, szczotka ugina się o ≤ 5 mm);
    # pozostałe – jawna lista modelu 1:1 (S.STYKI_1DO1). Złączne nigdy nie są stykiem zamierzonym.
    from fnmatch import fnmatchcase
    STYK_ZAMIERZONY = {("krancowka_Y_?", "zderzak_krancowki_Y_*"): 3.0, ("krancowka_X", "nakretka_X"): 3.0,
                       ("krancowka_Z", "stol_Z_SFU1605_wozek"): 3.0, ("oslona_odciag", "oslona_odciag_szczotka"): 5.0}

    def pomin(a, b):
        return a.grupa in ("rama", "material") and b.grupa in ("rama", "material")

    def styk(a, b):
        for (x, y), g in STYK_ZAMIERZONY.items():
            for p, q in ((a.nazwa, b.nazwa), (b.nazwa, a.nazwa)):
                if fnmatchcase(p, x) and fnmatchcase(q, y):
                    return g
        if a.nazwa.startswith(S.ZLACZNE) or b.nazwa.startswith(S.ZLACZNE):
            return None
        v = S.styk_1do1(a.nazwa, b.nazwa)
        return None if v is None else v[0]

    root = BETON if nazwa == "beton" else REPO / "cnc-drewno"
    return dict(nazwa=f"cnc-{nazwa} (model 1:1)", M=M, zloz=zloz, pomin=pomin, styk=styk, klatki=K,
                luzy=MB.LUZY_PONIZEJ_MIN, w_liscie=MB._w_liscie, kolory=S.KOLORY, konstr={},
                # kotwa_wkret: trzpień wkręta do betonu w posadzce (stopki kotwiące – opcja betonu, docs/15 rozdz. 6);
                # posadzka: bryła odniesienia z modelu (tylko beton)
                widoki=[], pod_posadzka_wolno=("frez", "sonda", "szczotka", "posadzka") + (("kotwa_wkret",) if nazwa == "beton" else ()),
                wyjscie=root / "cad" / "out",
                h=(0.0, float(np.mean(yo))), okno=dict(x=xo, y=yo, z=(z0, MB.Z_BAZA)), P=pr.P, losowe=8,
                katalog="blender_1do1_ruch", pamiec={}, tylko_ruchome=True,
                uzasadnienie="Sprawdzane tylko pary, które poruszają się względem siebie – pary nieruchome (śruba w swojej "
                             "płycie, nakrętka na wsporniku) sprawdza dokładnie (B-rep) `cad/szczegoly.py` w położeniu "
                             "odniesienia i 8 skrajnych. Styki zamierzone nie są pomijane: mają limit zagłębienia "
                             "(rolka krańcówki ↔ cel 3 mm, osłona ↔ szczotka 5 mm, reszta z S.STYKI_1DO1); "
                             "przekroczenie = KOLIZJA.")


# ------------------------------------------------------------------ kinematyka
def _bb(c):
    b = c.bryla.val().BoundingBox()
    return np.array([b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax])


def _czesci(pr, k):
    """Części w położeniu k; k['konstr'] = nazwa wariantu konstrukcji (łatka modelu na czas składania).
    Z pamięcią podręczną, gdy projekt ma klucz 'pamiec' (model 1:1 składa się ~13 s)."""
    pam = pr.get("pamiec")
    klucz = tuple(k.get(n) for n in ("tx", "ty", "tz", "sonda", "t", "konstr"))
    if pam is not None and klucz in pam:
        return pam[klucz]
    cofnij = pr["konstr"][k["konstr"]]() if k.get("konstr") else None
    try:
        wynik = {c.nazwa: c for c in pr["zloz"](k)}
    finally:
        if cofnij:
            cofnij()
    if pam is not None:
        pam[klucz] = wynik
    return wynik


def kinematyka(pr, wariant):
    """Współczynniki ruchu (cx, cy, cz) każdej części dla wariantu (sonda, t, konstr) – z różnic skończonych."""
    sonda, t, konstr = wariant
    hx, hy = pr["h"]
    hz = (t or 0.0) + 25.0
    H = dict(tx=hx, ty=hy, tz=hz, sonda=sonda, t=t, konstr=konstr)
    c0 = _czesci(pr, H)
    bb0 = {n: _bb(c) for n, c in c0.items()}
    wsp = {n: [0.0, 0.0, 0.0] for n in c0}
    for i, os_ in enumerate(("tx", "ty", "tz")):
        c1 = _czesci(pr, {**H, os_: H[os_] + DELTA})
        for n, c in c1.items():
            d = (_bb(c) - bb0[n])
            wsp[n][i] = float(d[i] / DELTA)
    for n in wsp:
        wsp[n] = [round(v, 6) for v in wsp[n]]
    return H, c0, bb0, wsp


def sprawdz_i_eksportuj(pr, seed=0):
    rng = random.Random(seed)
    K = pr["klatki"]
    warianty = sorted({(k["sonda"], k["t"], k["konstr"]) for k in K}, key=lambda w: (w[1] or 0, w[0], w[2] or ""))
    obiekty, siatki, problemy = [], {}, []
    t0 = time.time()
    for w in warianty:
        H, c0, bb0, wsp = kinematyka(pr, w)
        kw = [k for k in K if (k["sonda"], k["t"], k["konstr"]) == w]
        wysokosci = sorted({k["tz"] for k in kw})
        # próba: wszystkie wysokości w H(x, y), skrajne XY w H(z), 40 losowych klatek
        xs = sorted({k["tx"] for k in kw})
        ys = sorted({k["ty"] for k in kw})
        proby = [{**H, "tz": z} for z in wysokosci]
        proby += [{**H, "tx": x, "ty": y} for x in (xs[0], xs[-1]) for y in (ys[0], ys[-1])]
        nl = pr.get("losowe", 40)
        proby += [{**H, "tx": k["tx"], "ty": k["ty"], "tz": k["tz"]} for k in rng.sample(kw, min(nl, len(kw)))]
        zalezne_od_z = set()
        for p in proby:
            cz = _czesci(pr, p)
            d = np.array([p["tx"] - H["tx"], p["ty"] - H["ty"], p["tz"] - H["tz"]])
            for n, c in cz.items():
                if n not in wsp:
                    problemy.append(f"{n}: brak w położeniu odniesienia {w}")
                    continue
                przew = bb0[n] + np.tile(np.array(wsp[n]) * d, 2)
                if not np.allclose(przew, _bb(c), atol=1e-4):
                    zalezne_od_z.add(n)
        # części zależne od Z: kształt tylko od tz (sprawdzenie: ta sama tz, inne x, y -> przesunięcie sztywne XY)
        siatki_z = {}
        probka_z = rng.sample(kw, min(pr.get("losowe", 30), len(kw))) if pr.get("pamiec") is not None else None
        for n in sorted(zalezne_od_z):
            for z in wysokosci:
                cH = _czesci(pr, {**H, "tz": z})[n]
                siatki_z[(n, z)] = cH
            for k in (probka_z if probka_z is not None else rng.sample(kw, min(pr.get("losowe", 30), len(kw)))):
                cz = _czesci(pr, {**H, "tx": k["tx"], "ty": k["ty"], "tz": k["tz"]})[n]
                ref = _bb(siatki_z[(n, k["tz"])])
                d = np.array([(k["tx"] - H["tx"]) * wsp[n][0], (k["ty"] - H["ty"]) * wsp[n][1], 0.0])
                if not np.allclose(ref + np.tile(d, 2), _bb(cz), atol=1e-4):
                    problemy.append(f"{n}: kształt zależy nie tylko od Z ({w})")
        if w[2] is not None:
            # wariant konstrukcji: eksport tylko części innych niż w wersji bieżącej (reszta wspólna)
            baza = _czesci(pr, {**H, "konstr": None})
            inne = {n for n, c in c0.items() if n not in baza or not np.allclose(_bb(c), _bb(baza[n]), atol=1e-6)}
            if not inne:
                problemy.append(f"wariant {w[2]}: nie zmienia żadnej części")
            c0 = {n: c for n, c in c0.items() if n in inne}
        for n, c in c0.items():
            wariant_txt = {"sonda": w[0], "t": w[1], "konstr": w[2]}
            if n in zalezne_od_z:
                for z in wysokosci:
                    oid = f"{len(obiekty):03d}"
                    siatki[oid] = siatki_z[(n, z)].bryla.val().tessellate(TOL_CIECIWY, TOL_KATA)
                    obiekty.append(dict(id=oid, nazwa=n, grupa=c.grupa, kolor=pr["kolory"][c.kolor],
                                        wsp=[wsp[n][0], wsp[n][1], 0.0], h=[H["tx"], H["ty"], z], tylko_tz=z,
                                        **wariant_txt))
            else:
                oid = f"{len(obiekty):03d}"
                siatki[oid] = c.bryla.val().tessellate(TOL_CIECIWY, TOL_KATA)
                obiekty.append(dict(id=oid, nazwa=n, grupa=c.grupa, kolor=pr["kolory"][c.kolor], wsp=wsp[n],
                                    h=[H["tx"], H["ty"], H["tz"]], tylko_tz=None, **wariant_txt))
        print(f"  wariant sonda={w[0]} t={w[1]} konstr={w[2]}: {len(c0)} części eksportowanych, zależne od Z: {sorted(zalezne_od_z) or '–'}, "
              f"{len(proby)} położeń próbnych ({time.time() - t0:.0f} s)")
    # pary pomijane – po nazwach (reguły z cad/model.py)
    przyklad = {}
    for w in warianty:
        H = dict(tx=pr["h"][0], ty=pr["h"][1], tz=(w[1] or 0) + 25.0, sonda=w[0], t=w[1], konstr=w[2])
        for n, c in _czesci(pr, H).items():
            przyklad.setdefault(n, c)
    nazwy = sorted(przyklad)
    pomijane = [[a, b] for i, a in enumerate(nazwy) for b in nazwy[i + 1:] if pr["pomin"](przyklad[a], przyklad[b])]
    styki = []
    for i, a in enumerate(nazwy):
        for b in nazwy[i + 1:]:
            if [a, b] in pomijane:
                continue
            g = pr["styk"](przyklad[a], przyklad[b])
            if g is not None:
                styki.append([a, b, float(g)])
    luzy = []
    if pr.get("luzy"):
        for i, a in enumerate(nazwy):
            for b in nazwy[i + 1:]:
                v = pr["w_liscie"](a, b, pr["luzy"])
                if v is not None:
                    luzy.append([a, b, float(v[0])])
    return obiekty, siatki, pomijane, styki, luzy, problemy


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("projekt", choices=["beton", "drewno", "beton_1do1", "drewno_1do1"])
    ap.add_argument("--krok", type=float, default=5.0, help="krok trajektorii na obwodzie okna [mm]")
    ap.add_argument("--wyjscie", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.projekt.endswith("_1do1"):
        pr = _projekt_1do1(a.projekt.split("_")[0], a.krok)
    else:
        pr = (projekt_beton if a.projekt == "beton" else projekt_drewno)(a.krok)
    out = a.wyjscie or pr["wyjscie"] / pr.get("katalog", "blender")
    out.mkdir(parents=True, exist_ok=True)
    print(f"{pr['nazwa']}: {len(pr['klatki'])} klatek trajektorii")
    obiekty, siatki, pomijane, styki, luzy, problemy = sprawdz_i_eksportuj(pr)
    if problemy:
        print("BŁĄD kinematyki:\n" + "\n".join(problemy))
        return 1
    arr = {}
    for oid, (v, f) in siatki.items():
        arr[f"v{oid}"] = np.array([(p.x, p.y, p.z) for p in v], dtype=np.float64)
        arr[f"f{oid}"] = np.array(f, dtype=np.int32)
    np.savez_compressed(out / "siatki.npz", **arr)
    man = dict(projekt=pr["nazwa"], obiekty=obiekty, pomijane=pomijane, styki=styki, luzy=luzy, klatki=pr["klatki"],
               pod_posadzka_wolno=list(pr["pod_posadzka_wolno"]), okno={k: list(v) for k, v in pr["okno"].items()},
               tol_cieciwy=TOL_CIECIWY, delta=DELTA, widoki=pr.get("widoki", []),
               tylko_ruchome=bool(pr.get("tylko_ruchome", False)), uzasadnienie=pr.get("uzasadnienie", ""))
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    ntr = sum(len(f) for _, f in siatki.values())
    print(f"zapisano {out}/manifest.json i siatki.npz: {len(obiekty)} obiektów, {ntr} trójkątów, "
          f"{len(pomijane)} par nieruchomych pominiętych (sprawdza B-rep), {len(styki)} styków z limitem zagłębienia")
    return 0


if __name__ == "__main__":
    sys.exit(main())
