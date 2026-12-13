"""Model szczegółowy 1:1 (CadQuery): każda część z modelu uproszczonego (cad/model.py) zastąpiona kształtem
z wymiarami katalogowymi, z materiałem i pozycją BOM, plus wszystkie połączenia śrubowe, krańcówki,
skrzynka sterownika i przewody.

    python cad/szczegoly.py [beton|drewno]      STEP + siatki do Blendera + kontrola montażowa + docs/*_model_1do1.md

Zasada: część szczegółowa powstaje z GABARYTU części uproszczonej w tym samym położeniu (funkcja `detal`),
więc kinematyka, kontrola kolizji i rysunki płyt dalej mają jedno źródło prawdy (parametry.py → model.py →
plaskie.py). Otwory płyt są brane z cad/plaskie.py (te same co w DXF i szablonach 1:1); śruby stoją w tych
otworach.

Co jest PROPOZYCJĄ (nie wynika z wcześniejszej dokumentacji, dobrane w tym modelu i sprawdzone kolizjami):
miejsca krańcówek, skrzynka sterownika i jej układ, trasy przewodów, dławnice, kątowniki nakrętek.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import cadquery as cq

TU = Path(__file__).resolve().parent
if str(TU) not in sys.path:
    sys.path.insert(0, str(TU))
import czesci_1do1 as C  # noqa: E402

BETON = TU.parent
REPO = BETON.parent

# ------------------------------------------------------------------ materiały (kolor sRGB 0–1, metal, chropowatość, alfa)
MATERIALY = {
    "al_profil": ("aluminium 6063-T5 anodowane (profil V-slot)", (0.80, 0.81, 0.83), 1.0, 0.35, 1.0),
    "al_plyta": ("aluminium 6061-T6, blacha 1/4\" (6,35 mm)", (0.72, 0.74, 0.78), 1.0, 0.4, 1.0),
    "al_katownik": ("aluminium 6061-T6, kątownik 1/8\"", (0.66, 0.70, 0.76), 1.0, 0.45, 1.0),
    "al_odlew": ("aluminium – odlew (obejma, kątowniki narożne)", (0.60, 0.62, 0.64), 1.0, 0.55, 1.0),
    "znal": ("stop cynku ZAMAK – odlew (obudowy KP08, KFL08)", (0.56, 0.58, 0.60), 1.0, 0.45, 1.0),
    "stal_ocynk": ("stal 8.8 ocynkowana (pręty, nakrętki, podkładki)", (0.70, 0.72, 0.76), 1.0, 0.3, 1.0),
    "stal_czarna": ("stal 10.9 czerniona (śruby imbusowe)", (0.10, 0.10, 0.11), 1.0, 0.45, 1.0),
    "stal_nierdz": ("stal nierdzewna 304 (śruby trapezowe Tr8x8, wałki)", (0.80, 0.80, 0.82), 1.0, 0.2, 1.0),
    "stal_lozysk": ("stal łożyskowa 100Cr6 (łożyska, wkładki)", (0.76, 0.77, 0.80), 1.0, 0.25, 1.0),
    "stal_rura": ("stal A500 – rura 1\"×2\"×14 ga (2,1 mm), surowa", (0.28, 0.29, 0.31), 1.0, 0.6, 1.0),
    "stal_uchwyt": ("stal 3 mm czarna (uchwyt NEMA 17, BOM N8)", (0.13, 0.13, 0.14), 1.0, 0.5, 1.0),
    "stal_s235": ("stal S235 – kątownik 60×60×5 (stopki kotwiące, BOM R11), malowana", (0.20, 0.22, 0.24), 1.0, 0.55,
                  1.0),
    "pom_czarny": ("POM (poliacetal) – kółka V", (0.06, 0.06, 0.07), 0.0, 0.4, 1.0),
    "pom_zloty": ("POM – nakrętka antyluzowa (kolor złoty wg oferty)", (0.86, 0.66, 0.22), 0.0, 0.35, 1.0),
    "guma": ("guma (podstawy stopek, podkładki)", (0.04, 0.04, 0.04), 0.0, 0.9, 1.0),
    "braz": ("brąz (tulejki sondy)", (0.76, 0.52, 0.26), 1.0, 0.35, 1.0),
    "stojan": ("blachy elektrotechniczne lakierowane (stojan NEMA 17)", (0.07, 0.07, 0.08), 0.3, 0.5, 1.0),
    "al_silnik": ("aluminium – pokrywy silnika", (0.82, 0.83, 0.85), 1.0, 0.3, 1.0),
    "frezarka_al": ("aluminium – korpus silnika frezarki", (0.12, 0.47, 0.50), 0.6, 0.4, 1.0),
    "frezarka_tw": ("tworzywo – pokrywa frezarki", (0.06, 0.06, 0.07), 0.0, 0.5, 1.0),
    "pc_oslona": ("poliwęglan przezroczysty (osłona odciągu)", (0.95, 0.80, 0.15), 0.0, 0.1, 0.45),
    "szczotka": ("włosie nylonowe (szczotka osłony)", (0.05, 0.05, 0.05), 0.0, 0.9, 1.0),
    "pvc": ("PVC (króciec odciągu)", (0.20, 0.20, 0.22), 0.0, 0.6, 1.0),
    "diament": ("stal + spiek diamentowy (frez)", (0.62, 0.55, 0.38), 1.0, 0.5, 1.0),
    "abs_skrzynka": ("ABS szary (puszka sterownika) – półprzezroczysty na renderach", (0.70, 0.72, 0.74), 0.0, 0.5, 0.35),
    "pcb": ("laminat FR4, maska czarna (SKR Pico)", (0.05, 0.05, 0.08), 0.2, 0.4, 1.0),
    "pcb_ziel": ("laminat FR4 zielony / tworzywo mikrołącznika", (0.10, 0.10, 0.12), 0.0, 0.5, 1.0),
    "stal_perf": ("stal ocynkowana (obudowa zasilacza LRS-150-24)", (0.74, 0.75, 0.77), 1.0, 0.45, 1.0),
    "czerwony": ("tworzywo czerwone (grzybek E-stop)", (0.80, 0.05, 0.04), 0.0, 0.4, 1.0),
    "zolty": ("tworzywo żółte (tabliczka E-stop)", (0.95, 0.80, 0.05), 0.0, 0.5, 1.0),
    "tw_czarne": ("tworzywo czarne (złącza, dławnice, przekaźnik IoT)", (0.08, 0.08, 0.09), 0.0, 0.6, 1.0),
    "tw_biale": ("tworzywo białe (listwa zaciskowa)", (0.90, 0.90, 0.88), 0.0, 0.6, 1.0),
    "przewod_silnik": ("przewód 22 AWG 4-żyłowy ekranowany (E6) – silniki", (0.10, 0.10, 0.12), 0.0, 0.6, 1.0),
    "przewod_sygnal": ("przewód 22 AWG 4-żyłowy ekranowany (E6) – krańcówki, sonda", (0.30, 0.45, 0.80), 0.0, 0.6, 1.0),
    "przewod_230": ("przewód zasilający 3 × 1 mm² (230/120 V AC)", (0.92, 0.92, 0.92), 0.0, 0.6, 1.0),
    "przewod_24": ("przewód 2 × 0,75 mm² (24 V DC, sterowanie przekaźnika)", (0.75, 0.10, 0.10), 0.0, 0.6, 1.0),
    "balast": ("piasek w worku PP (balast P2)", (0.76, 0.66, 0.45), 0.0, 0.9, 1.0),
    "zielony": ("tworzywo zielone (przycisk START)", (0.10, 0.60, 0.20), 0.0, 0.5, 1.0),
    "pa_prowadnik": ("poliamid czarny (prowadnik kablowy 15 × 30)", (0.05, 0.05, 0.06), 0.0, 0.55, 1.0),
    "drewno": ("drewno (materiał obrabiany)", (0.80, 0.62, 0.40), 0.0, 0.7, 1.0),
    "posadzka": ("beton", (0.55, 0.55, 0.53), 0.0, 0.9, 1.0),
}
KOLORY = {k: v[1] for k, v in MATERIALY.items()}


@dataclass
class Detal:
    nazwa: str
    bryla: cq.Workplane
    grupa: str
    mat: str
    bom: str = ""
    opis: str = ""
    sztuki: dict = field(default_factory=dict)
    zespol: str = ""

    @property
    def kolor(self):      # zgodność z cad/blender/eksport.py (klucz w KOLORY)
        return self.mat


def _bb(w):
    b = w.val().BoundingBox()
    return b


# ------------------------------------------------------------------ wczytanie projektu
def _laduj(sciezka: Path, nazwa: str, model_dla_importu=None):
    zapis = sys.modules.get("model")
    if model_dla_importu is not None:
        sys.modules["model"] = model_dla_importu
    try:
        spec = importlib.util.spec_from_file_location(nazwa, sciezka)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nazwa] = mod
        spec.loader.exec_module(mod)
    finally:
        if model_dla_importu is not None:
            if zapis is None:
                sys.modules.pop("model", None)
            else:
                sys.modules["model"] = zapis
    return mod


class Projekt:
    """Model uproszczony projektu (beton/drewno) + rysunki płyt (otwory) + stałe."""

    def __init__(self, nazwa: str, M=None):
        self.nazwa = nazwa
        if nazwa == "beton":
            self.M = M or _laduj(BETON / "cad" / "model.py", "model_beton")
            self.MB = self.M
            self.PL = _laduj(BETON / "cad" / "plaskie.py", "plaskie_beton_1do1", self.M)
            pw = bool(getattr(self.M.P, "PROWADNIKI", False))
            plyty = {"plyta_wozka_Y_R": self.PL.plyta_wozka_y("R", pw), "plyta_wozka_Y_L": self.PL.plyta_wozka_y("L", pw),
                     "plyta_wozka_X": self.PL.plyta_wozka_x(), "plyta_narozna": self.PL.plyta_narozna(),
                     "jarzmo_pionowe": self.PL.jarzmo_X_pionowe()}
            self.jarzmo_k2_nad = False          # tor 2080 w bazie (K1): k2 pod płytką poziomą, jak w drewnie
            self.zj = self.M.JARZMO_ZJ
        else:
            self.M = M or _laduj(REPO / "cnc-drewno" / "cad" / "model.py", "model_drewno")
            self.MB = self.M.MB
            self.PL = _laduj(REPO / "cnc-drewno" / "cad" / "plaskie.py", "plaskie_drewno_1do1", self.M)
            PB = self.PL.PB
            plyty = {"plyta_wozka_Y_R": PB.plyta_wozka_y("R"), "plyta_wozka_Y_L": PB.plyta_wozka_y("L"),
                     "plyta_wozka_X": self.PL.plyta_wozka_x_2080(), "plyta_narozna": PB.plyta_narozna(),
                     "jarzmo_pionowe": PB.jarzmo_X_pionowe()}
            self.jarzmo_k2_nad = False
            self.zj = self.MB.JARZMO_ZJ
        if nazwa == "beton":
            self.P = self.M.P
        else:                                   # parametry betonu nadpisane wariantem drewnianym
            from types import SimpleNamespace
            d = {k: getattr(self.MB.P, k) for k in dir(self.MB.P) if not k.startswith("_")}
            d.update({k: getattr(self.M.P, k) for k in dir(self.M.P) if not k.startswith("_")})
            self.P = SimpleNamespace(**d)
        self.plyty = plyty


# ------------------------------------------------------------------ zbieracz złącznych (jedna bryła na nośnik i materiał)
class Zlaczne:
    def __init__(self):
        self.k = {}      # (nazwa, grupa, mat, bom) -> [bryły]
        self.szt = {}    # (nazwa, grupa, mat, bom) -> {opis: n}

    def dodaj(self, nazwa, grupa, mat, bom, bryly, sztuki=None):
        key = (nazwa, grupa, mat, bom)
        self.k.setdefault(key, []).extend(bryly)
        if sztuki:
            C.dodaj_sztuki(self.szt.setdefault(key, {}), sztuki)

    def polaczenie(self, nosnik, grupa, pol: C.Polaczenie, kier, p, rowek=None, bom="R6"):
        """Śruba stalowa czarna; nakrętki/podkładki ocynkowane osobno (inny materiał)."""
        br = pol.bryly(kier, p, rowek)
        sruby, reszta, szt_s, szt_r = [], [], {}, {}
        for i, b in enumerate(br):
            (sruby if self._czy_sruba(pol, i) else reszta).append(b)
        for k, v in pol.sztuki.items():
            (szt_s if k.startswith("śruba") else szt_r)[k] = v
        self.dodaj(f"sruby_{nosnik}", grupa, "stal_czarna", bom, sruby, szt_s)
        if reszta:
            self.dodaj(f"nakretki_{nosnik}", grupa, "stal_ocynk", bom, reszta, szt_r)

    @staticmethod
    def _czy_sruba(pol, i):
        return pol.i_sruby == i

    def detale(self, zespol):
        from collections import Counter
        ile = Counter(n for (n, g, m, b) in self.k)
        out = []
        for (n, g, m, b), br in self.k.items():
            nn = n if ile[n] == 1 else f"{n}_{b}"
            out.append(Detal(nn, C.zlacz(br), g, m, b, "złączne", self.szt.get((n, g, m, b), {}), zespol.get(n, "")))
        return out


# ------------------------------------------------------------------ płyty z otworami
def _plyta(bryla, otwory, wymiar, os_otworu, fazy=()):
    """Wycina otwory (lista (p3d, d)) w bryle płyty; fazy: (p3d, d_fazy, kierunek_w_głąb) – stożek 90° pod łeb."""
    w = bryla
    L = wymiar + 2
    for (p, d) in otwory:
        kier = {"X": "+X", "Y": "+Y", "Z": "+Z"}[os_otworu]
        q = list(p)
        q["XYZ".index(os_otworu)] -= 1
        w = w.cut(C.ustaw(C.walec(d / 2, 0, L), kier, tuple(q)))
    for (p, D, kier) in fazy:
        stozek = C.obrot([(0, -0.01), (D / 2 + 0.01, -0.01), (0, D / 2)])
        w = w.cut(C.ustaw(stozek, kier, p))
    return w


def _otwory_uv(cz, mapuj, pomin_trasuj=False):
    out = []
    for o in cz.otwory:
        if pomin_trasuj and o.trasuj:
            continue
        d = o.d
        for m in (3, 4, 5, 8):
            if f"gwint M{m}" in o.opis:
                d = float(m)          # w modelu gwint = średnica nominalna (na rysunku: wiertło)
        out.append((mapuj(o.x, o.y), d, o))
    return out


def _ustaw_x(w, kier, p, kier_x):
    """C.ustaw z takim obrotem wokół lokalnego Z, by lokalna oś +X trafiła w kier_x."""
    cel = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}[kier_x]
    for a in (0.0, 90.0, 180.0, 270.0):
        t = C.ustaw(C.pudlo(9.9, 10.1, -0.1, 0.1, -0.1, 0.1), kier, (0, 0, 0), a).val().Center()
        if abs(t.x - 10 * cel[0]) < 0.5 and abs(t.y - 10 * cel[1]) < 0.5 and abs(t.z - 10 * cel[2]) < 0.5:
            return C.ustaw(w, kier, p, a)
    raise ValueError(f"_ustaw_x: {kier} {kier_x}")


# ------------------------------------------------------------------ detal
def pakiet_dystansu(dyst):
    if not math.isclose(dyst, 4.0 + C.ZL[5]["hp"], abs_tol=1e-6):
        raise ValueError("Dystans wspornika nie odpowiada R10 i podkładce")
    return C.zlacz([C.tuleja(5, 2.6, 0, 4), C.podkladka(5, 4)])


class Detalizator:
    def __init__(self, pr: Projekt):
        self.pr, self.M, self.MB, self.P = pr, pr.M, pr.MB, pr.P
        self.uwagi = []

    # ---------------------------------------------------------- główna funkcja
    def detal(self, czesci, elektronika=False):
        self.Z = Zlaczne()
        self.zespol = {}
        self.krancowki = []
        self._krancowka_z_dane = None
        out = []
        by = tx = ty = tz = None
        for c in czesci:
            b = _bb(c.bryla)
            if c.nazwa == "belka_rura_1x2":
                by = (b.ymin + b.ymax) / 2
            if c.nazwa.startswith("frez_"):
                tx, ty, tz = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, b.zmin
        self.by, self.tx, self.ty, self.tz = by, tx, ty, tz
        imiona = {c.nazwa for c in czesci}
        self._z_obejmy = min(_bb(c.bryla).zmin for c in czesci if c.nazwa.startswith("uchwyt_65"))
        self.sonda = "sonda_ramie" in imiona
        self.prowadniki = "prowadnik_X_ogniwa" in imiona    # beton z prowadnikami: _trasy_prowadniki + kontrola
        for c in czesci:
            fn = self._handler(c.nazwa)
            wynik = fn(c, _bb(c.bryla)) if fn else None
            if wynik is None:
                wynik = [Detal(c.nazwa, c.bryla, c.grupa, self._mat_domyslny(c), "", "bryła z modelu uproszczonego")]
            out += wynik
        out += self._dodatki()
        out += self.Z.detale(self.zespol)
        if elektronika:
            out += self.skrzynka()
        for d in out:
            if not d.zespol:
                d.zespol = self._zespol(d)
        return out

    def _zespol(self, d):
        n = d.nazwa
        for pre, z in (("skrzynka", "elektronika"), ("przekaznik", "elektronika"), ("przewod", "przewody"),
                       ("krancowka", "krańcówki"), ("material", "materiał"), ("krazek", "materiał"),
                       ("prowadnik", "prowadniki kablowe"), ("korytko", "prowadniki kablowe"),
                       ("katownik_korytka", "prowadniki kablowe"), ("wspornik_prowadnika", "prowadniki kablowe")):
            if n.startswith(pre):
                return z
        return {"rama": "rama", "brama": "brama (oś Y)", "wozek_x": "wózek X", "z": "oś Z i frezarka",
                "kupne": "napędy", "material": "materiał"}.get(d.grupa, d.grupa)

    @staticmethod
    def _mat_domyslny(c):
        n = c.nazwa
        if n.startswith(("sonda",)):
            return "al_plyta"
        if n.startswith(("wspornik", "katownik", "jarzmo")):
            return "al_katownik"
        if n.startswith("material"):
            return "drewno"
        if n.startswith(("podkladka",)):
            return "guma"
        if n.startswith("krazek"):
            return "stal_nierdz"
        return "al_plyta"

    def _handler(self, n):
        tab = [("poprzeczka", self.profil), ("szyna_Y", self.profil), ("tor_X", self.profil),
               ("belka_rura", self.rura), ("plyta_narozna", self.plyta_narozna), ("stopka_srodkowa", self.stopka),
               ("stopka", self.stopka), ("lozysko_KP08", self.kp08), ("sruba_Y", self.sruba_y),
               ("sprzeglo_Y", self.sprzeglo_y), ("silnik_Y", self.silnik_y), ("plyta_wozka_Y", self.plyta_y),
               ("kolo_Y", self.kolo), ("kolo_X", self.kolo), ("nakretka_Y", self.nakretka_y),
               ("sruba_X", self.sruba_x), ("pret_M8", self.pret), ("silnik_X", self.silnik_x),
               ("plyta_wozka_X", self.plyta_x), ("nakretka_X", self.nakretka_x), ("jarzmo_nakretki_X_katowniki",
                                                                                   self.katowniki_jarzma),
               ("jarzmo_nakretki_X", self.jarzmo), ("katownik_jarzma", self.katowniki_jarzma),
               ("stol_Z", self.stol_z), ("silnik_Z", self.silnik_z), ("frezarka", self.frezarka),
               ("uchwyt_65", self.uchwyt), ("tulejka_nakretka", self.tulejka), ("frez_", self.frez),
               ("oslona_odciag", self.oslona), ("krociec", self.krociec), ("sonda", self.sonda_cz),
               ("podkladka_stopka", self.podkladka_gumowa), ("wspornik_stopki", self.wspornik_stopki),
               ("gniazdo_GX16", self.gx16), ("material", self.material), ("krazek", self.krazek),
               ("posadzka", self.posadzka_cz), ("balast", self.balast_cz), ("czujnik_dlugosci", self.czujnik_dl),
               ("podkladka_odniesienia", self.podkladka_odn), ("podkladka_wspornik", self.podkladka_wsp),
               ("wzorzec_poslizgu", self.wzorzec_cz),
               ("katownik_nakretki_Y", self.pomin), ("zderzak_krancowki_Y", self.zderzak_y),
               ("kotwa_katownik", self.kotwa_katownik), ("kotwa_wkret", self.kotwa_wkret),
               ("prowadnik_", self.prowadnik_cz), ("korytko_X", self.korytko_x),
               ("katownik_korytka_X", self.katownik_korytka), ("wspornik_prowadnika_X", self.wsp_prowadnika_x),
               ("wspornik_prowadnika_Y_ruchomy", self.wsp_prowadnika_y_ruch),
               ("wspornik_prowadnika_Y_staly", self.wsp_prowadnika_y_staly)]
        for pre, fn in tab:
            if n.startswith(pre):
                return fn
        return None

    # ---------------------------------------------------------- rama
    def profil(self, c, b):
        dims = [b.xlen, b.ylen, b.zlen]
        osi = "XYZ"
        i = max(range(3), key=lambda k: dims[k])
        L = dims[i]
        if i == 0:
            w = C.vslot(L, b.ylen, b.zlen, "YZ").translate((b.xmin, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2))
        elif i == 1:
            w = C.vslot(L, b.xlen, b.zlen, "XZ").translate(((b.xmin + b.xmax) / 2, b.ymax, (b.zmin + b.zmax) / 2))
        else:
            w = C.vslot(L, b.xlen, b.ylen, "XY").translate(((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, b.zmin))
        prz = sorted([round(dims[k]) for k in range(3) if k != i])
        return [Detal(c.nazwa, w, c.grupa, "al_profil", "R1", f"profil {prz[0]}{prz[1]} V-slot, {L:.0f} mm, oś {osi[i]}")]

    def rura(self, c, b):
        P = self.P
        L = b.xlen
        zew = cq.Workplane("YZ").rect(P.RURA_B, P.RURA_H).extrude(L).edges("|X").fillet(2 * P.RURA_T)
        wew = cq.Workplane("YZ").rect(P.RURA_B - 2 * P.RURA_T, P.RURA_H - 2 * P.RURA_T).extrude(L).edges("|X") \
            .fillet(P.RURA_T)
        w = zew.cut(wew).translate((b.xmin, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2))
        return [Detal(c.nazwa, w, c.grupa, "stal_rura", "R2", f"rura 1\"×2\"×14 ga, {L:.1f} mm, końce planowane")]

    def plyta_narozna(self, c, b):
        MB, P = self.MB, self.P
        sx = 1 if b.xmin + b.xmax > 0 else -1
        sy = 1 if b.ymin + b.ymax > 0 else -1
        cz = self.pr.plyty["plyta_narozna"]
        x0, y0 = MB.RAIL_X - 20, MB.POP_Y - P.NAROZNA_WEWN        # jak plaskie.plyta_narozna

        def mapuj(u, v):
            return (sx * (x0 + u), sy * (y0 + v), b.zmin)
        otw = _otwory_uv(cz, mapuj)
        w = _plyta(c.bryla, [(p, d) for p, d, o in otw], b.zlen, "Z")
        nos = c.nazwa
        for p, d, o in otw:
            if "poprzeczka" in o.opis:
                pol = C.Polaczenie(5, P.GRUBOSC_PLYTY, "7380", "T", podkl_leb=True)
                self.Z.polaczenie(nos, c.grupa, pol, "+Z", (p[0], p[1], b.zmin), rowek="X")
            elif "KP08" in o.opis:
                pass                                    # w kp08()
            elif "silnik" in o.opis:
                if sy < 0:                              # uchwyt silnika Y tylko z przodu
                    pol = C.Polaczenie(5, P.GRUBOSC_PLYTY + 3.0, "4762", "nakretka", podkl_leb=True)
                    self.Z.polaczenie(nos, c.grupa, pol, "-Z", (p[0], p[1], b.zmax), bom="R6")
        # kątowniki narożne szyna ↔ poprzeczka (2 na złącze, od wewnątrz ramy)
        out = [Detal(c.nazwa, w, c.grupa, "al_plyta", "R3", f"płyta narożna {cz.w:g} × {cz.h:g} (plaskie.plyta_narozna, DXF)")]
        out += self._katowniki_narozne(sx, sy)
        return out

    def _katowniki_narozne(self, sx, sy):
        MB, P = self.MB, self.P
        br, nos = [], f"katowniki_narozne_{sx:+d}{sy:+d}"
        xs = sx * (MB.RAIL_X - 10)               # wewnętrzna ściana szyny
        z0 = P.Z_POPRZECZKA[1]
        for dy in (-10, 10):
            yc = sy * MB.POP_Y + dy
            k = self._katownik_narozny()
            # lokalnie: pion w płaszczyźnie X = 0 (od strony +X), półka pozioma w −X
            if sx < 0:
                k = k.mirror("YZ")
            br.append(k.translate((xs, yc, z0)))
            # śruba w półce poziomej (rowek górny poprzeczki, wzdłuż X) i w pionowej (rowek szyny Z 65, wzdłuż Y)
            pol = C.Polaczenie(5, 4.0, "7380", "T", podkl_leb=False)
            self.Z.polaczenie(nos, "rama", pol, "-Z", (xs - sx * 10, yc, z0 + 4.0), rowek="X")
            pol = C.Polaczenie(5, 4.0, "7380", "T", podkl_leb=False)
            self.Z.polaczenie(nos, "rama", pol, "+X" if sx > 0 else "-X", (xs - sx * 4.0, yc, z0 + 10), rowek="Y")
        return [Detal(nos, C.zlacz(br), "rama", "al_odlew", "R9", "kątownik narożny 20×20×20 (2 na złącze)",
                      {"kątownik narożny 2020 (R9)": 2}, "rama")]

    @staticmethod
    def _katownik_narozny():
        """Kątownik odlewany 20 × 20 × 20, ścianki 4, żebro; narożnik w (0,0,0): pion X ∈ (−4, 0), półka Z ∈ (0, 4),
        rozciąga się w −X i +Z, szerokość Y ±10. Otwory Ø5,5 w środku półek."""
        k = C.pudlo(-20, 0, -10, 10, 0, 4).union(C.pudlo(-4, 0, -10, 10, 0, 20))
        for y0 in (-10.0, 8.5):          # dwa żebra boczne (środek wolny na łby śrub)
            zebro = cq.Workplane("XZ", origin=(0, y0 + 1.5, 0)).polyline([(-4, 4), (-18, 4), (-4, 18)]).close().extrude(1.5)
            k = k.union(zebro)
        k = k.cut(C.ustaw(C.walec(2.75, -1, 6), "+Z", (-10, 0, -1))).cut(C.ustaw(C.walec(2.75, -1, 6), "+X", (-5, 0, 10)))
        return k

    def stopka(self, c, b):
        P = self.P
        xc, yc = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        z_top = b.zmax
        guma = C.walec(20.0 if b.xlen > 30 else b.xlen / 2, 0, 6).translate((xc, yc, 0))
        if c.nazwa.startswith("stopka_srodkowa"):
            guma = C.walec(b.xlen / 2 if b.xlen < 45 else 20.0, 0, 6).translate((xc, yc, 0))
        stal = C.walec(18, 6, 8).union(C.obrot([(0, 8), (8, 8), (5, 14), (0, 14)])).union(C.walec(5, 8, z_top))
        stal = stal.translate((xc, yc, 0))
        # nakrętki: pod i nad płytą/półką (z modelu: talerz ↔ płyta)
        if c.nazwa.startswith("stopka_srodkowa"):
            z_plyta = self.M.WSP_Z[0]
            nak = [C.nakretka(10, 0).translate((xc, yc, z_plyta - C.ZL[10]["m"]))]
            szt = {"nakrętka M10 ISO 4032": 1}
            opis = "stopka M10 pod osią szyny (kontra pod półką wspornika)"
        else:
            z_spod = P.H_STOPA - P.GRUBOSC_PLYTY
            nak = [C.nakretka(10, 0).translate((xc, yc, z_spod - C.ZL[10]["m"])),
                   C.podkladka(10, 0).translate((xc, yc, P.H_STOPA)),
                   C.nakretka(10, 0).translate((xc, yc, P.H_STOPA + C.ZL[10]["hp"]))]
            szt = {"nakrętka M10 ISO 4032": 2, "podkładka M10 ISO 7089": 1}
            opis = "stopka poziomująca M10, talerz Ø36 z przegubem, guma Ø40 (R5)"
        return [Detal(c.nazwa + "_guma", guma, c.grupa, "guma", "R5", "podstawa gumowa stopki"),
                Detal(c.nazwa, C.zlacz([stal] + nak), c.grupa, "stal_ocynk", "R5", opis, szt)]

    def podkladka_gumowa(self, c, b):
        return [Detal(c.nazwa, c.bryla, c.grupa, "guma", "R10", "podkładka antypoślizgowa pod stopką")]

    def wspornik_stopki(self, c, b):
        s = 1 if b.xmin + b.xmax > 0 else -1
        MB, M = self.MB, self.M
        nos = c.nazwa
        xw = s * M.WSP_X[0]                          # wewnętrzna płaszczyzna pionu
        dyst = getattr(M, "WSP_DYST", 0.0)
        tul = []
        zo, do = MB.WSP_OTW_Z, MB.WSP_OTW_D
        for dy in (-10, 10):
            pol = C.Polaczenie(3, M.WSP_T + dyst, "7380", "T")
            self.Z.polaczenie(nos, "rama", pol, "+X" if s > 0 else "-X", (xw, dy, zo), rowek="Y")
            if dyst:
                tul.append(C.ustaw(pakiet_dystansu(dyst), "+X" if s > 0 else "-X", (xw + s * M.WSP_T, dy, zo)))
        if tul:
            self.Z.dodaj(f"tulejki_{nos}", "rama", "al_katownik", "R4b", tul, {"tulejka Al Ø10 × 4 (dystans wspornika)": 2, "podkładka M5 ISO 7089": 2})
        x_lo = min(xw, xw + s * M.WSP_T)
        otw = [((x_lo, dy, zo), do) for dy in (-10, 10)]
        w = _plyta(c.bryla, otw, 10, "X")
        w = w.cut(C.walec(4.25, 0, 100).translate((s * M.STOPKA_SR_X, 0, 0)))
        return [Detal(c.nazwa, w, c.grupa, "al_katownik", "R4b", "wspornik stopki środkowej – kątownik 2\"")]

    def kotwa_katownik(self, c, b):
        """Stopka kotwiąca (opcja, P.STOPKI_KOTWIACE): kątownik stalowy przykręcony 2 × M5 + nakrętka T do bocznego
        rowka poprzeczki (fasolki pionowe ±KOTWA_FASOLKA – regulacja wysokości stopek), półka na posadzce z otworem
        Ø8,5 na wkręt do betonu. Wymiary: geometria.KOTWA_* (jak cad/model.py stopki_kotwiace, plaskie.kotwa_katownik)."""
        MB, P = self.MB, self.P
        sx = 1 if b.xmin + b.xmax > 0 else -1
        sy = 1 if b.ymin + b.ymax > 0 else -1
        x = sx * P.KOTWA_X
        T, f = MB.KOTWA_T, P.KOTWA_FASOLKA
        y_lic = sy * (MB.KOTWA_Y0 + T)               # zewnętrzna powierzchnia ramienia pionowego (pod łbem)
        y_lo = min(sy * MB.KOTWA_Y0, y_lic)
        w = c.bryla
        nos = c.nazwa
        for dx in (-P.KOTWA_M5_DX, P.KOTWA_M5_DX):
            fas = C.pudlo(x + dx - 2.75, x + dx + 2.75, y_lo - 1, y_lo + T + 1, MB.KOTWA_Z_M5 - f, MB.KOTWA_Z_M5 + f)
            for dz in (-f, f):
                fas = fas.union(C.ustaw(C.walec(2.75, 0, T + 2), "+Y", (x + dx, y_lo - 1, MB.KOTWA_Z_M5 + dz)))
            w = w.cut(fas)
            pol = C.Polaczenie(5, T, "7380", "T", podkl_leb=True)
            self.Z.polaczenie(nos, "rama", pol, "-Y" if sy > 0 else "+Y", (x + dx, y_lic, MB.KOTWA_Z_M5), rowek="X")
        w = w.cut(C.walec(P.KOTWA_OTW_D / 2, -1, T + 1).translate((x, sy * MB.KOTWA_OTW_Y, 0)))
        return [Detal(c.nazwa, w, c.grupa, "stal_s235", "R11",
                      f"stopka kotwiąca – kątownik {MB.KOTWA_A:g}×{MB.KOTWA_A:g}×{T:g} × {P.KOTWA_L:g} "
                      "(plaskie.kotwa_katownik, DXF; opcja – tylko gdy zlecenie wymaga kotwienia)")]

    def kotwa_wkret(self, c, b):
        """Wkręt do betonu z łbem sześciokątnym SW13 (Eurotec Rock 7,5) i kołnierzem (BOM R12; Ø kołnierza 17 –
        przybliżenie, NIEZWERYFIKOWANE): kołnierz na półce kątownika, trzpień
        w posadzce (pod Z = 0 – poza kontrolą kolizji, posadzka nie jest bryłą modelu)."""
        MB, P = self.MB, self.P
        xc, yc = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        d, L, _, _ = P.KOTWA_WKRET
        T = MB.KOTWA_T
        w = C.walec(8.5, T, T + 1.5).union(C.szesciokat(13.0, T + 1.5, T + 6.5)).union(C.walec(d / 2, T - L, T))
        w = w.translate((xc, yc, 0))
        return [Detal(c.nazwa, w, c.grupa, "stal_ocynk", "R12",
                      f"wkręt do betonu {d:g}×{L:g} z łbem sześciokątnym i kołnierzem (otwór Ø6, głęb. ≥ "
                      f"{P.KOTWA_WKRET[2]:g} mm)", {"wkręt do betonu 7,5×60 (R12)": 1})]

    # ---------------------------------------------------------- prowadniki kablowe (beton, P.PROWADNIKI, docs/12)
    def _jezyk(self, nazwa):
        """Język złącza `nazwa` (prowadnik_X/Y_zlacze_ruchome/stale): (os_, ruch, punkty (x, y) 2 × M4, z0 – spód
        języka, z1 – wierzch języka). Język = przedłużenie ścianki mocującej poza korpus (cad/model.py _zlacze)."""
        M = self.M
        os_ = "X" if "_X_" in nazwa else "Y"
        ruch = "ruchome" in nazwa
        if os_ == "X":
            m = (self.tx + M.PROW_X_XM) if ruch else M.PROW_X_XF
            u = m + M.PROW_ZK + M.PROW_ZJ / 2
            yc = self.by + M.PROW_X_YC
            pts = [(u, yc - M.PROW_OTW_B), (u, yc + M.PROW_OTW_B)]
            z0 = M.PROW_X_ZG if ruch else M.PROW_X_ZD
            return os_, ruch, pts, z0, z0 + M.PROW_SC
        m = (self.by + M.PROW_Y_YM) if ruch else M.PROW_Y_YF
        u = m - M.PROW_ZK - M.PROW_ZJ / 2
        pts = [(M.PROW_Y_XC - M.PROW_OTW_B, u), (M.PROW_Y_XC + M.PROW_OTW_B, u)]
        z0 = M.PROW_Y_ZG if ruch else M.PROW_Y_ZD + M.PROW_H - M.PROW_SC      # ruchome: dolna ścianka, stałe: górna
        return os_, ruch, pts, z0, z0 + M.PROW_SC

    def prowadnik_cz(self, c, b):
        M = self.M
        if c.nazwa.endswith("_ogniwa"):
            os_ = "X" if "_X_" in c.nazwa else "Y"
            dl = (M.PROW_X_L if os_ == "X" else M.PROW_Y_L) + math.pi * M.PROW_R
            return [Detal(c.nazwa, c.bryla, c.grupa, "pa_prowadnik", "R13",
                          f"prowadnik kablowy {M.PROW_h:g} × {M.PROW_w:g} R{M.PROW_R:g} (oś {os_}): odcinki proste "
                          f"{M.PROW_X_L if os_ == 'X' else M.PROW_Y_L:.0f} mm + łuk 180° = {dl:.0f} mm między złączami "
                          "(ogniwa w modelu jako rura – podziałka NIEZWERYFIKOWANE)")]
        os_, ruch, pts, z0, z1 = self._jezyk(c.nazwa)
        w = c.bryla
        for (x, y) in pts:
            w = w.cut(C.walec(2.25, z0 - 1, z1 + 1).translate((x, y, 0)))
        nos = c.nazwa
        if os_ == "X" or ruch:
            # łeb na języku, nakrętka pod płytką wspornika X / pod półką korytka / pod ramieniem wspornika Y
            grub = M.PROW_SC + (M.PLASK[1] if os_ == "Y" else M.WSP_PX_T if ruch else M.KAT_T)
            for (x, y) in pts:
                self.Z.polaczenie(nos, c.grupa, C.Polaczenie(4, grub, "7380", "nakretka"), "-Z", (x, y, z1), bom="R13")
        else:
            # złącze stałe Y: język pod półką wspornika – łeb na wsporniku, nakrętka pod językiem
            for (x, y) in pts:
                self.Z.polaczenie(nos, c.grupa, C.Polaczenie(4, M.PLASK[1] + M.PROW_SC, "7380", "nakretka"), "-Z",
                                  (x, y, M.WSP_PYS_Z[0] + M.PLASK[1]), bom="R13")
        return [Detal(c.nazwa, w, c.grupa, "pa_prowadnik", "R13",
                      f"złącze końcowe prowadnika (oś {os_}, {'ruchome' if ruch else 'stałe'}) – bryła zastępcza: korpus "
                      f"{M.PROW_ZK:g} + język {M.PROW_ZJ:g} z 2 × Ø4,5 (wymiary złącza NIEZWERYFIKOWANE – trasować z części)")]

    def _otwory_jezyka(self, w, nazwa_zlacza, z0, z1):
        for (x, y) in self._jezyk(nazwa_zlacza)[2]:
            w = w.cut(C.walec(2.25, z0 - 1, z1 + 1).translate((x, y, 0)))
        return w

    def korytko_x(self, c, b):
        M = self.M
        w = self._otwory_jezyka(c.bryla, "prowadnik_X_zlacze_stale", M.KORYTKO_Z[0], M.KORYTKO_Z[0] + M.KAT_T)
        y0 = self.by + M.KORYTKO_Y[0]
        for s in (-1, 1):                     # M5 kątowników narożnych w półce pionowej
            w = w.cut(C.ustaw(C.walec(2.75, -1, M.KAT_T + 2), "+Y",
                              (s * (M.PY_X_IN - 10.0), y0, M.KAT_KORYTKA_Z + 10.0)))
        L = M.KORYTKO_X[1] - M.KORYTKO_X[0]
        return [Detal(c.nazwa, w, c.grupa, "al_katownik", "R4c",
                      f"korytko łańcucha X – kątownik Al 2\" × 2\" × 1/8\", {L:.0f} mm (plaskie.korytko_X, DXF): półka "
                      "pozioma pod łańcuchem, pionowa z przodu")]

    def katownik_korytka(self, c, b):
        M = self.M
        s = 1 if b.xmin + b.xmax > 0 else -1
        xp = s * M.PY_X_IN                    # wewnętrzna ściana płyty wózka Y
        ya = self.by + M.KORYTKO_Y[0] + M.KAT_T
        zc = M.KAT_KORYTKA_Z + 10.0
        # lokalnie (_katownik_narozny): pion X ∈ (−4, 0) → na płycie; półka Z ∈ (0, 4) → na pionie korytka
        k = C.przestaw(self._katownik_narozny(), ((s, 0, 0), (0, 0, -s), (0, 1, 0)), (xp, ya, zc))
        nos = c.nazwa
        # M5 → płyta wózka Y: łeb w kątowniku, nakrętka na zewnątrz płyty
        pol = C.Polaczenie(5, 4.0 + self.P.GRUBOSC_PLYTY, "7380", "nakretka")
        self.Z.polaczenie(nos, c.grupa, pol, "+X" if s > 0 else "-X", (xp - s * 4.0, ya + 10.0, zc), bom="R9")
        # M5 → półka pionowa korytka: łeb w kątowniku, nakrętka z przodu korytka
        pol = C.Polaczenie(5, 4.0 + M.KAT_T, "7380", "nakretka")
        self.Z.polaczenie(nos, c.grupa, pol, "-Y", (xp - s * 10.0, ya + 4.0, zc), bom="R9")
        return [Detal(c.nazwa, k, c.grupa, "al_odlew", "R9", "kątownik narożny 20×20×20 – korytko X ↔ płyta wózka Y",
                      {"kątownik narożny 2020 (R9)": 1})]

    def wsp_prowadnika_x(self, c, b):
        M = self.M
        z0, z1 = M.PROW_X_ZG - M.WSP_PX_T, M.PROW_X_ZG
        w = self._otwory_jezyka(c.bryla, "prowadnik_X_zlacze_ruchome", z0, z1)
        _, k2, _ = self._sruby_jarzma(self.tx)
        for (x, y) in k2:                     # śruby k2 jarzma przechodzą przez płytkę (pakiet + WSP_PX_T)
            w = w.cut(C.walec(2.25, z0 - 1, z1 + 1).translate((x, y, 0)))
        return [Detal(c.nazwa, w, c.grupa, "al_plyta", "R3",
                      f"wspornik złącza ruchomego łańcucha X – płytka Al 1/4\" {b.xlen:.0f} × {b.ylen:.1f} na jarzmie "
                      "(plaskie.wspornik_prowadnika_X, DXF), dociśnięta śrubami k2 jarzma")]

    def wsp_prowadnika_y_ruch(self, c, b):
        M, P = self.M, self.P
        xo = M.PY_X_IN + P.GRUBOSC_PLYTY       # zewnętrzna ściana prawej płyty wózka Y
        t = M.PLASK[1]
        w = self._otwory_jezyka(c.bryla, "prowadnik_Y_zlacze_ruchome", M.WSP_PY_Z, M.WSP_PY_Z + t)
        nos = c.nazwa
        for (dy, z) in M.WSP_PY_OTW:          # 2 × M5 przez płaskownik i płytę: łeb na zewnątrz, nakrętka wewnątrz
            w = w.cut(C.ustaw(C.walec(2.75, -1, t + 2), "+X", (xo, self.by + dy, z)))
            pol = C.Polaczenie(5, t + P.GRUBOSC_PLYTY, "7380", "nakretka")
            self.Z.polaczenie(nos, c.grupa, pol, "-X", (xo + t, self.by + dy, z), bom="R14")
        return [Detal(c.nazwa, w, c.grupa, "al_katownik", "R14",
                      f"wspornik złącza ruchomego łańcucha Y – płaskownik Al {M.PLASK[0]:g} × {t:g} gięty 90° "
                      "(plaskie.wspornik_prowadnika_Y_ruchomy, DXF): pion 2 × M5 na płycie wózka Y R, ramię nad łańcuchem")]

    def wsp_prowadnika_y_staly(self, c, b):
        M, MB = self.M, self.MB
        t = M.PLASK[1]
        w = self._otwory_jezyka(c.bryla, "prowadnik_Y_zlacze_stale", M.WSP_PYS_Z[0], M.WSP_PYS_Z[0] + t)
        nos = c.nazwa
        xw = M.WSP_PYS_X[0]
        dyst = M.WSP_X[0] + M.WSP_T + M.WSP_DYST - (xw + t)    # do wewnętrznej ściany szyny (jak wspornik stopki)
        yc = sum(M.WSP_PYS_Y) / 2
        tul = []
        for dy in (-10.0, 10.0):              # M3 + nakrętka T w rowku Z 65 szyny, tulejka 4 mm i podkładka 1 mm
            w = w.cut(C.ustaw(C.walec(MB.WSP_OTW_D / 2, -1, t + 2), "+X", (xw - 1, yc + dy, MB.WSP_OTW_Z)))
            pol = C.Polaczenie(3, t + dyst, "7380", "T")
            self.Z.polaczenie(nos, c.grupa, pol, "+X", (xw, yc + dy, MB.WSP_OTW_Z), rowek="Y", bom="R6b")
            tul.append(C.ustaw(pakiet_dystansu(dyst), "+X", (xw + t, yc + dy, MB.WSP_OTW_Z)))
        self.Z.dodaj(f"tulejki_{nos}", c.grupa, "al_katownik", "R10", tul, {"tulejka Al Ø10 × 4 (dystans wspornika)": 2, "podkładka M5 ISO 7089": 2})
        return [Detal(c.nazwa, w, c.grupa, "al_katownik", "R14",
                      f"wspornik złącza stałego łańcucha Y – płaskownik Al {M.PLASK[0]:g} × {t:g} gięty 90° "
                      "(plaskie.wspornik_prowadnika_Y_staly, DXF): pion 2 × M3 + nakrętka T na szynie Y R, półka pod kółkami")]

    def kp08(self, c, b):
        P = self.P
        xc, yc = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        obud, wkl = C.kp08()
        obud = C.ustaw(obud, "-Y", (xc, yc, P.Z_SRUBA_Y))
        wkl = C.ustaw(wkl, "-Y", (xc, yc, P.Z_SRUBA_Y))
        for dx in (-21, 21):
            # tylne KP08, otwór wewnętrzny: pod łbem półka zderzaka krańcówki Y (3,18 mm)
            zd = self.MB.KAT_T if (yc > 0 and abs(xc + dx) < abs(xc)) else 0.0
            pol = C.Polaczenie(5, 6.0 + P.GRUBOSC_PLYTY + zd, "4762", "nakretka", podkl_leb=True)
            self.Z.polaczenie(c.nazwa, c.grupa, pol, "-Z", (xc + dx, yc, P.H_STOPA + 6.0 + zd))
        return [Detal(c.nazwa, obud, c.grupa, "znal", "N5", "KP08 – oprawa stojąca, wys. osi 15"),
                Detal(c.nazwa + "_wkladka", wkl, c.grupa, "stal_lozysk", "N5", "wkładka łożyska 608 z wkrętami")]

    def sruba_y(self, c, b):
        xc, zc = (b.xmin + b.xmax) / 2, (b.zmin + b.zmax) / 2
        w = C.ustaw(C.walec(4.0, 0, b.ylen), "+Y", (xc, b.ymin, zc))
        return [Detal(c.nazwa, w, c.grupa, "stal_nierdz", "N2", f"śruba trapezowa Tr8x8 (4-zwojna), {b.ylen:.1f} mm")]

    def sprzeglo_y(self, c, b):
        xc, zc = (b.xmin + b.xmax) / 2, (b.zmin + b.zmax) / 2
        w = C.ustaw(C.sprzeglo(), "+Y", (xc, b.ymin, zc))
        return [Detal(c.nazwa, w, c.grupa, "al_silnik", "N7", "sprzęgło spiralne 5–8 Ø19 × 25 (wałek 12 mm, śruba 12 mm)")]

    def _silnik(self, nazwa, grupa, kier, p, obrot_z=0.0, bom="N9", dl=48.0,
                opis="17HS19-2004S1 42,3 × 48, 0,59 N·m, 2,0 A"):
        pok, stoj, wal, zl = C.nema17(dl)
        ust = lambda w: C.ustaw(w, kier, p, obrot_z)  # noqa: E731
        return [Detal(nazwa, ust(stoj), grupa, "stojan", bom, opis),
                Detal(nazwa + "_pokrywy", ust(pok), grupa, "al_silnik", bom, "pokrywy aluminiowe silnika"),
                Detal(nazwa + "_walek", ust(wal), grupa, "stal_nierdz", bom, "wałek Ø5 × 24 z płaskiem"),
                Detal(nazwa + "_zlacze", ust(zl), grupa, "tw_czarne", bom, "złącze JST PH 6 pin (przewód 1 m w komplecie)")]

    def silnik_y(self, c, b):
        P, MB = self.P, self.MB
        xc = (b.xmin + b.xmax) / 2
        s = 1 if xc > 0 else -1
        ym = b.ymax                                           # czoło silnika
        out = self._silnik(c.nazwa, c.grupa, "+Y", (xc, ym, P.Z_SRUBA_Y), 0.0 if s > 0 else 180.0)
        # uchwyt NEMA 17 (N8, stal 3 mm): ściana między silnikiem a sprzęgłem, podstawa POD płytą narożną
        z_pod = P.H_STOPA - P.GRUBOSC_PLYTY
        sciana = C.pudlo(xc - 21.15, xc + 21.15, ym, ym + 3.0, z_pod - 3.0, P.Z_SRUBA_Y + 21.15)
        sciana = sciana.cut(C.ustaw(C.walec(11.25, -1, 5), "+Y", (xc, ym - 1, P.Z_SRUBA_Y)))
        for dx in (-15.5, 15.5):
            for dz in (-15.5, 15.5):
                sciana = sciana.cut(C.ustaw(C.walec(1.7, -1, 5), "+Y", (xc + dx, ym - 1, P.Z_SRUBA_Y + dz)))
        y_pl = -(MB.POP_Y - P.NAROZNA_WEWN + P.PLYTA_NAROZNA[1])            # przednia krawędź płyty narożnej
        y1 = y_pl + 14.5
        podst = C.pudlo(xc - 21.15, xc + 21.15, ym, y1, z_pod - 3.0, z_pod)
        for dx in (-12, 12):
            podst = podst.cut(C.walec(2.75, z_pod - 4, z_pod + 1).translate((xc + dx, y_pl + 8, 0)))
        out.append(Detal(f"uchwyt_silnika_Y_{'L' if s < 0 else 'R'}", sciana.union(podst), c.grupa, "stal_uchwyt", "N8",
                         f"uchwyt NEMA 17 – podstawa pod płytą narożną, skrócona do {y1 - ym:.1f} mm (nakrętka stopki)"))
        self.uwagi.append(("uchwyt silnika Y", "podstawa uchwytu N8 musi leżeć POD płytą narożną (oś silnika 15 mm nad "
                           "płytą = wysokość osi KP08; zwykły uchwyt na płycie dałby oś ~25 mm wyżej) i być skrócona do "
                           f"{y1 - ym:.0f} mm – inaczej trafia w dolną nakrętkę stopki M10"))
        for dx in (-15.5, 15.5):
            for dz in (-15.5, 15.5):
                pol = C.Polaczenie(3, 3.0, "4762", "gwint", gwint=4.5)
                self.Z.polaczenie(c.nazwa, c.grupa, pol, "-Y", (xc + dx, ym + 3.0, P.Z_SRUBA_Y + dz), bom="N8")
        return out

    # ---------------------------------------------------------- brama
    def plyta_y(self, c, b):
        P, MB = self.P, self.MB
        s = 1 if b.xmin + b.xmax > 0 else -1
        st = "R" if s > 0 else "L"
        cz = self.pr.plyty[f"plyta_wozka_Y_{st}"]
        by = (b.ymin + b.ymax) / 2
        x_in, x_out = s * MB.PY_X_IN, s * (MB.PY_X_IN + P.GRUBOSC_PLYTY)

        def mapuj(u, v):
            return (min(x_in, x_out), b.ymin + u, b.zmin + v)
        otw = _otwory_uv(cz, mapuj)
        fazy = []
        kier_zew = "+X" if s > 0 else "-X"
        kier_wew = "-X" if s > 0 else "+X"
        for p, d, o in otw:
            q = (x_in, p[1], p[2])
            if "nakrętki Y" in o.opis or ("silnik X" in o.opis and "M3" in o.opis):
                D = C.ZL[5]["dk10642"] + 2 * C.WPUSZCZENIE if d > 5 else C.ZL[3]["dk10642"] + 0.4
                fazy.append((q, D, kier_zew))
        w = _plyta(c.bryla, [(p, d) for p, d, o in otw], b.xlen, "X", fazy)
        out = [Detal(c.nazwa, w, c.grupa, "al_plyta", "R3", f"płyta wózka Y {st} {P.PLYTA_Y[0]:g} × {P.PLYTA_Y[1]:g} (plaskie, DXF)")]
        nos = c.nazwa
        for p, d, o in otw:
            q = (x_in, p[1], p[2])
            if "silnik X" in o.opis and "M3" in o.opis:
                pol = C.Polaczenie(3, P.GRUBOSC_PLYTY, "10642", "gwint", gwint=4.5)
                self.Z.polaczenie(nos, c.grupa, pol, kier_zew, q, bom="N9")
            elif "KFL08" in o.opis and "M5" in o.opis:
                pol = C.Polaczenie(5, 4.5 + P.GRUBOSC_PLYTY, "4762", "nakretka", podkl_leb=True)
                self.Z.polaczenie(nos, c.grupa, pol, kier_wew, (x_out + s * 4.5, p[1], p[2]), bom="N6")
        # krańcówka Y na zewnętrznej ścianie, tylny dolny narożnik – rolka uderza w KP08 przy Y max (propozycja)
        self._krancowka_y(s, by, x_out)
        if s > 0:
            self._krancowka_x(by)
        return out

    def _krancowka_y(self, s, by, x_out):
        MB = self.MB
        yk, zk = MB.KRANC_Y
        t = MB.KRANC_Y_PODKL
        xp = x_out + s * t                               # zewnętrzna ściana podkładki
        # mikrołącznik: lokalne X → +Z (rolka na dole), Y → +Y (dźwignia do tyłu), Z → −X; na podkładce 3/16"
        w = C.przestaw(C.mikrolacznik(), ((0, 0, 1), (0, 1, 0), (-1, 0, 0)),
                       (xp + 6.4 if s > 0 else xp, by + yk, zk))
        n = f"krancowka_Y_{'R' if s > 0 else 'L'}"
        x0, x1 = sorted((x_out, xp))
        pod = C.pudlo(x0, x1, by + yk - MB.KRANC_Y_PODKL_WYS, by + yk + 10.0, zk, zk + 20.0)
        for (dy, z) in MB.KRANC_Y_OTW:
            pod = pod.cut(C.ustaw(C.walec(1.7, -1, t + 2), "+X", (x0 - 1, by + dy, z)))
        self.krancowki.append((n, w, "brama", "krańcówka Y (bazowanie +Y, auto-squaring) – rolka najeżdża na zderzak "
                               "(kątownik na uchu tylnego KP08) 0,5 mm za Y max"))
        self.krancowki.append((n.replace("krancowka", "krancowka_podkladka"), pod, "brama",
                               f"podkładka krańcówki Y: ścinek płyty Al 1/4\" ({t:.2f} mm) 14 × 20"))
        for (dy, z) in MB.KRANC_Y_OTW:
            pol = C.Polaczenie(3, 6.4 + t, "4762", "gwint", gwint=5.0)   # M3×16: 3,25 mm gwintu w płycie (>1 d)
            self.Z.polaczenie(n, "brama", pol, "-X" if s > 0 else "+X", (xp + s * 6.4, by + dy, z), bom="E5")

    def _krancowka_x(self, by):
        MB, P = self.MB, self.P
        x0 = MB.PY_X_IN                                         # wewnętrzna ściana prawej płyty
        y_s = by + MB.SRUBA_X_DY
        xk, zk = MB.KRANC_X                                     # początek korpusu (X), spód korpusu (Z)
        # mikrołącznik: lokalne X → +X, Y → −Z (dźwignia w dół), Z → +Y; rolka trafia w półkę F kątownika nakrętki X
        w = C.przestaw(C.mikrolacznik(), ((1, 0, 0), (0, 0, -1), (0, 1, 0)), (xk, y_s - 3.2, zk + 10.0))
        pas = C.pudlo(xk, x0 - 3.18, y_s + 3.2, y_s + 6.4, zk, zk + 19.05)          # płaskownik 1/8" × 3/4" gięty
        stopa = C.pudlo(x0 - 3.18, x0, y_s + 3.2, y_s + 19.2, zk, zk + 19.05)
        wsp = pas.union(stopa)
        for x in (xk + 5.15, xk + 14.65):
            wsp = wsp.cut(C.ustaw(C.walec(1.6, -1, 6), "+Y", (x, y_s + 2, zk + 7.0)))
        dy_w, zs_w = MB.KRANC_X_WSP
        for z in zs_w:
            wsp = wsp.cut(C.ustaw(C.walec(1.6, -1, 6), "+X", (x0 - 4.2, by + dy_w, z)))
        self.krancowki.append(("krancowka_X", w, "brama", "krańcówka X (bazowanie +X) – rolka na czole bloku "
                               "nakrętki X przy X ≈ +242"))
        self.krancowki.append(("krancowka_X_wspornik", wsp, "brama", "wspornik krańcówki X: płaskownik Al 1/8\" × 3/4\" "
                               "gięty 90° (pas + stopa na prawej płycie)"))
        for x in (xk + 5.15, xk + 14.65):
            pol = C.Polaczenie(3, 6.4 + 3.2, "4762", "nakretka")
            self.Z.polaczenie("krancowka_X", "brama", pol, "+Y", (x, y_s - 3.2, zk + 7.0), bom="E5")
        # stopa → płyta: M3 w gwint płyty od wewnątrz (nakrętka po stronie zewnętrznej wchodziła w pokrywę silnika X)
        for z in zs_w:
            pol = C.Polaczenie(3, 3.18, "4762", "gwint", gwint=P.GRUBOSC_PLYTY)
            self.Z.polaczenie("krancowka_X", "brama", pol, "+X", (x0 - 3.18, by + dy_w, z), bom="E5")

    def kolo(self, c, b):
        P, MB = self.P, self.MB
        xc, yc, zc = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2
        k, loz = C.kolo_v()
        if c.nazwa.startswith("kolo_Y"):
            s = 1 if xc > 0 else -1
            kier_osi = "+X"
            x_out = s * (MB.PY_X_IN + P.GRUBOSC_PLYTY)
            x_in = s * MB.PY_X_IN
            p_leb, kier = (x_out, yc, zc), ("-X" if s > 0 else "+X")
            gora = zc > P.Z_SZYNA[1]
            nos, grupa = f"plyta_wozka_Y_{'R' if s > 0 else 'L'}", c.grupa
            p_wew = (x_in, yc, zc)
        else:
            kier_osi = "+Y"
            y_front = self.by + MB.PX_Y[0]
            p_leb, kier = (xc, y_front, zc), "+Y"
            gora = zc > MB.BELKA_ZC
            nos, grupa = "plyta_wozka_X", c.grupa
            p_wew = (xc, self.by + MB.PX_Y[1], zc)
        # górne kółka: tulejka mimośrodowa – oś kółka przesunięta o 0,79 mm względem otworu Ø7,2 (ustawienie
        # neutralne: mimośród wzdłuż szyny, docisk regulowany obrotem przy montażu)
        e = (0.0, 0.79, 0.0) if c.nazwa.startswith("kolo_Y") else (0.79, 0.0, 0.0)
        if not gora:
            e = (0.0, 0.0, 0.0)
        xc, yc, zc = xc + e[0], yc + e[1], zc + e[2]
        p_leb = (p_leb[0] + e[0], p_leb[1] + e[1], p_leb[2] + e[2])
        kolo = C.ustaw(k, kier_osi, (xc, yc, zc))
        loz = C.ustaw(loz, kier_osi, (xc, yc, zc))
        grub = P.GRUBOSC_PLYTY + P.DYSTANS_KOLA + 10.23
        # kółka dolne wózka Y: łeb grzybkowy ISO 7380 (niski – pod krańcówką Y), pozostałe ISO 4762
        leb = "7380" if (c.nazwa.startswith("kolo_Y") and not gora) else "4762"
        pol = C.Polaczenie(5, grub, leb, "nakretka", podkl_leb=False)
        self.Z.polaczenie(nos, grupa, pol, kier, p_leb, bom="N1")
        # tulejka: dystansowa (dół) albo mimośrodowa (góra) – od wewnętrznej ściany płyty do kółka
        tul = C.tulejka_mimosrodowa(P.DYSTANS_KOLA, P.GRUBOSC_PLYTY) if gora else C.tulejka_dystansowa(P.DYSTANS_KOLA)
        if gora:
            p_otw = p_wew                                   # oś otworu w płycie (czop tulejki)
            os_e = "+Y" if c.nazwa.startswith("kolo_Y") else "+X"
            tul_w = _ustaw_x(tul, kier, p_otw, os_e)
        else:
            tul_w = C.ustaw(tul, kier, p_wew)
        self.Z.dodaj(f"tulejki_{nos}", grupa, "stal_nierdz", "N1", [tul_w],
                     {"tulejka mimośrodowa 6 mm (N1)" if gora else "tulejka dystansowa 6 mm (N1)": 1})
        return [Detal(c.nazwa, kolo, c.grupa, "pom_czarny", "N1", "kółko V Ø24,4 × 10,2 POM"),
                Detal(c.nazwa + "_lozyska", loz, c.grupa, "stal_lozysk", "N1", "2 × łożysko 625-2RS")]

    def nakretka_y(self, c, b):
        """Blok antyluzowy Tr8 (HW1021GC, 34 × 33 × 12) pod półką poziomą kątownika 2" przykręconego do
        zewnętrznej ściany płyty wózka Y (przegląd W7: nakrętka Ø13 z M3 na PCD 16 miała ~0 mm ścianki)."""
        P, MB = self.P, self.MB
        xs, yb = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        s = 1 if xs > 0 else -1
        by = yb - MB.KNY_DY
        t, T, A = P.GRUBOSC_PLYTY, MB.KAT_T, MB.KAT2_A
        x_out, x_in = s * (MB.PY_X_IN + t), s * MB.PY_X_IN
        z0 = MB.KNY_Z0
        xa0, xa1 = sorted((x_out, x_out + s * T))
        xb0, xb1 = sorted((x_out, x_out + s * A))
        y0, y1 = yb - MB.KNY_L / 2, yb + MB.KNY_L / 2
        kat = C.pudlo(xa0, xa1, y0, y1, z0, z0 + A).union(C.pudlo(xb0, xb1, y0, y1, z0, z0 + T))
        for (dy, z) in MB.KNY_OTW:
            kat = kat.cut(C.ustaw(C.walec(2.75, -1, T + 2), "+X", (xa0 - 1, by + dy, z)))
        yo = yb + MB.BLOK_OTW[1]
        otw_b = [(xs + k * MB.BLOK_OTW[0], yo) for k in (-1, 1)]
        for (x, y) in otw_b:
            kat = kat.cut(C.walec(2.75, z0 - 1, z0 + T + 1).translate((x, y, 0)))
        blok = C.blok_antyluzowy().translate((xs, yb, P.Z_SRUBA_Y))
        nos = f"katownik_nakretki_Y_{s:+d}"
        # blok → półka: M5 ISO 7380 od góry, nakrętka samokontrująca w gnieździe bloku (dno gniazda 7 mm od czoła)
        for (x, y) in otw_b:
            pol = C.Polaczenie(5, T + MB.BLOK[2], "7380", "gniazdo", gniazdo=T + MB.BLOK[2] - 5.0)
            self.Z.polaczenie(nos, c.grupa, pol, "-Z", (x, y, z0 + T), bom="N4")
        # kątownik → płyta wózka Y: M5 ISO 10642 od wewnątrz płyty (fazowane), nakrętka na półce pionowej
        for (dy, z) in MB.KNY_OTW:
            pol = C.Polaczenie(5, t + T - C.WPUSZCZENIE, "10642", "nakretka")
            self.Z.polaczenie(nos, c.grupa, pol, "+X" if s > 0 else "-X", (x_in + s * C.WPUSZCZENIE, by + dy, z), bom="R6")
        return [Detal(c.nazwa, blok, c.grupa, "pom_zloty", "N4", "blok nakrętki antyluzowej Tr8x8 (OpenBuilds/Rat Rig "
                      "HW1021GC) 34 × 33 × 12, 2 × M5, gniazda na nakrętki"),
                Detal(nos, kat, c.grupa, "al_katownik", "R4b",
                      f"kątownik nakrętki Y 2\" × 2\" × 1/8\", {MB.KNY_L:g} mm: półka pionowa na płycie (2 × M5 "
                      "stożkowe), pozioma nad śrubą Y – blok pod nią")]

    def pomin(self, c, b):
        """Część wykonana razem z inną (np. kątownik nakrętki Y w nakretka_y)."""
        return []

    def zderzak_y(self, c, b):
        """Zderzak krańcówki Y: odcinek kątownika 1,5" na uchu tylnego KP08 (pod jego wewnętrzną śrubą M5)."""
        MB = self.MB
        s = 1 if b.xmin + b.xmax > 0 else -1
        w = c.bryla.cut(C.walec(2.75, b.zmin - 1, b.zmin + MB.KAT_T + 1).translate(
            (s * (MB.SRUBA_Y_X - 21.0), MB.KP08_Y, 0)))
        return [Detal(c.nazwa, w, c.grupa, "al_katownik", "R4", "zderzak krańcówki Y: kątownik 1,5\" × 1/8\" odcinek "
                      f"{MB.ZDERZAK_Y_X[1] - MB.ZDERZAK_Y_X[0]:g} mm, półka pozioma przycięta (plaskie: zderzak_krancowki_Y)")]

    def sruba_x(self, c, b):
        MB = self.MB
        yc, zc = (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2
        x0, x1 = MB.SRUBA_X_KONIEC
        w = C.ustaw(C.walec(4.0, 0, x1 - x0), "+X", (x0, yc, zc))
        out = [Detal(c.nazwa, w, c.grupa, "stal_nierdz", "N3", f"śruba trapezowa Tr8x8, {x1 - x0:.1f} mm "
                     f"(lista cięcia przed modelem 1:1: 720 mm)")]
        spr = C.ustaw(C.sprzeglo(), "-X", (MB.SPRZEGLO_X0 + MB.SPRZEGLO[1], yc, zc))
        out.append(Detal("sprzeglo_X", spr, c.grupa, "al_silnik", "N7", "sprzęgło spiralne 5–8 – wewnątrz prawej płyty"))
        kfl, wkl = C.kfl08()
        xf = -(MB.PY_X_IN + self.P.GRUBOSC_PLYTY)
        out.append(Detal("lozysko_KFL08", C.ustaw(kfl, "-X", (xf, yc, zc), 90.0), c.grupa, "znal", "N6",
                         "KFL08 na zewnętrznej ścianie lewej płyty"))
        out.append(Detal("lozysko_KFL08_wkladka", C.ustaw(wkl, "-X", (xf, yc, zc), 90.0), c.grupa, "stal_lozysk", "N6",
                         "wkładka 608 z wkrętami"))
        pier = C.ustaw(C.tuleja(8.0, 4.0, 0, 8.0), "+X", (-MB.PY_X_IN, yc, zc))
        out.append(Detal("pierscien_ustalajacy_X", pier, c.grupa, "stal_ocynk", "N6", "pierścień ustalający Ø8 z wkrętem"))
        return out

    def pret(self, c, b):
        MB, P = self.MB, self.P
        yc, zc = (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2
        L_pr = 2 * (MB.PY_X_IN + P.GRUBOSC_PLYTY) + 24
        w = C.ustaw(C.walec(4.0, 0, L_pr), "+X", (-L_pr / 2, yc, zc))
        br = []
        for s in (-1, 1):
            xo = s * (MB.PY_X_IN + P.GRUBOSC_PLYTY)
            k = "+X" if s > 0 else "-X"
            br.append(C.ustaw(C.podkladka(8), k, (xo, yc, zc)))
            br.append(C.ustaw(C.nakretka(8), k, (xo + s * C.ZL[8]["hp"], yc, zc)))
        return [Detal(c.nazwa, w, c.grupa, "stal_ocynk", "R8", f"pręt gwintowany M8 × {L_pr:.0f} (ściąga belkę)"),
                Detal(c.nazwa + "_nakretki", C.zlacz(br), c.grupa, "stal_ocynk", "R8", "2 × podkładka + 2 × nakrętka M8",
                      {"nakrętka M8 ISO 4032": 2, "podkładka M8 ISO 7089": 2})]

    def silnik_x(self, c, b):
        MB, P = self.MB, self.P
        yc, zc = (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2
        return self._silnik(c.nazwa, c.grupa, "-X", (MB.PY_X_IN + P.GRUBOSC_PLYTY, yc, zc))

    # ---------------------------------------------------------- wózek X
    def plyta_x(self, c, b):
        P = self.P
        cz = self.pr.plyty["plyta_wozka_X"]
        y0 = b.ymin

        def mapuj(u, v):
            return (b.xmin + u, y0, b.zmin + v)
        otw = _otwory_uv(cz, mapuj)
        fazy = []
        for p, d, o in otw:
            if "jarzma" in o.opis:
                fazy.append(((p[0], y0, p[2]), C.ZL[4]["dk10642"] + 0.4, "+Y"))
            elif "stół Z" in o.opis:
                fazy.append(((p[0], b.ymax, p[2]), C.ZL[5]["dk10642"] + 2 * C.WPUSZCZENIE, "-Y"))
        w = _plyta(c.bryla, [(p, d) for p, d, o in otw], b.ylen, "Y", fazy)
        nos = "plyta_wozka_X"
        tx = (b.xmin + b.xmax) / 2
        for p, d, o in otw:
            if "stół Z" in o.opis:
                # łeb stożkowy wpuszczony od strony toru X (łeb walcowy: 0,75 mm do toru 2080 – test ruchu 1:1)
                pol = C.Polaczenie(5, P.GRUBOSC_PLYTY - C.WPUSZCZENIE, "10642", "gwint", gwint=8.0)
                self.Z.polaczenie(nos, c.grupa, pol, "-Y", (p[0], b.ymax - C.WPUSZCZENIE, p[2]), bom="N10")
            elif "jarzma" in o.opis:
                pol = C.Polaczenie(4, P.GRUBOSC_PLYTY + 3.2, "10642", "nakretka")
                self.Z.polaczenie(nos, c.grupa, pol, "+Y", (p[0], y0, p[2]), bom="R6")
        out = [Detal(c.nazwa, w, c.grupa, "al_plyta", "R3", "płyta wózka X 150 × 150 (plaskie, DXF)")]
        self._krancowka_z_dane = (tx, b)
        return out

    def _geom_jarzma(self, tx):
        MB, P = self.MB, self.P
        zj = self.pr.zj
        yn = self.by + MB.JARZMO_YN
        yp = self.by + MB.PX_Y[1]
        return zj, zj + P.GRUBOSC_PLYTY, yn, yp

    def _sruby_jarzma(self, tx):
        """(x, y) śrub M4 pionowych k1/k2 i z śrub poziomych k2 → płytka pionowa. k1: y = płyta X + 12 (nakrętka
        pod płytką mija rurę), k2: y = płytka pionowa − 22."""
        MB = self.MB
        K = self.M if hasattr(self.M, "JARZMO_K1_DY") and self.M is not MB else MB
        zj, zt, yn, yp = self._geom_jarzma(tx)
        ka, kb = MB.KAT_JARZMA
        y1, y2 = yp + K.JARZMO_K1_DY, yn - K.JARZMO_K2_DY
        zk2 = zt + 3.2 + (kb - 3.2) / 2 if self.pr.jarzmo_k2_nad else zj - 3.2 - (kb - 3.2) / 2
        return [(tx + dx, y1) for dx in (-7.0, 7.0)], [(tx + dx, y2) for dx in (-7.0, 7.0)], zk2

    def jarzmo(self, c, b):
        MB, P = self.MB, self.P
        tx = (b.xmin + b.xmax) / 2
        zj, zt, yn, yp = self._geom_jarzma(tx)
        otw = []
        k1, k2, zk2 = self._sruby_jarzma(tx)
        # M4 kątowników w płytce poziomej (pionowo)
        for (x, y) in k1 + k2:
            otw.append(((x, y, zj - 1), 4.5))
        w = _plyta(c.bryla, otw, 20, "Z")
        # M4 kątownika k2 w płytce pionowej (wzdłuż Y)
        for (x, _) in k2:
            w = w.cut(C.ustaw(C.walec(2.25, -1, 10), "+Y", (x, yn - 1, zk2)))
            pol = C.Polaczenie(4, 3.2 + P.GRUBOSC_PLYTY, "7380", "nakretka")
            self.Z.polaczenie("jarzmo_X", "wozek_x", pol, "+Y", (x, yn - 3.2, zk2))
        for (x, y) in k1:
            pol = C.Polaczenie(4, P.GRUBOSC_PLYTY + 3.2, "7380", "nakretka")
            self.Z.polaczenie("jarzmo_X", "wozek_x", pol, "-Z", (x, y, zt + 3.2))
        for (x, y) in k2:
            # beton z prowadnikami: na płytce poziomej leży płytka wspornika łańcucha X (te same śruby k2)
            pol = C.Polaczenie(4, P.GRUBOSC_PLYTY + 3.2 + (self.M.WSP_PX_T if self.prowadniki else 0.0), "7380",
                               "nakretka")
            if self.pr.jarzmo_k2_nad:
                self.Z.polaczenie("jarzmo_X", "wozek_x", pol, "-Z", (x, y, zt + 3.2))
            else:
                self.Z.polaczenie("jarzmo_X", "wozek_x", pol, "+Z", (x, y, zj - 3.2))
        # M5 kątownika nakrętki X w płytce pionowej (wzdłuż Y)
        for (dx, z) in MB.KNX_OTW:
            w = w.cut(C.ustaw(C.walec(2.75, -1, 10), "+Y", (tx + dx, yn - 1, z)))
        return [Detal(c.nazwa, w, c.grupa, "al_plyta", "R3", "jarzmo nakrętki X: płytka pozioma nad rurą/torem i pionowa za "
                      "nakrętką, Al 1/4\"")]

    def katowniki_jarzma(self, c, b):
        MB = self.MB
        tx = (b.xmin + b.xmax) / 2
        zj, zt, yn, yp = self._geom_jarzma(tx)
        k1, k2, zk2 = self._sruby_jarzma(tx)
        w = c.bryla
        for (x, y) in k1 + k2:
            w = w.cut(C.walec(2.25, zj - 10, zt + 10).translate((x, y, 0)))
        for (x, _) in k2:                                   # pionowa półka k2 → płytka pionowa jarzma
            w = w.cut(C.ustaw(C.walec(2.25, -1, 6), "+Y", (x, yn - 5, zk2)))
        # pionowa półka k1 → płyta wózka X (otwory „kątownik jarzma” z plaskie; śruby w plyta_x)
        for o in self.pr.plyty["plyta_wozka_X"].otwory:
            if "jarzma" in o.opis:
                x = tx - self.pr.plyty["plyta_wozka_X"].w / 2 + o.x
                z = MB.PX_Z[0] + o.y
                w = w.cut(C.ustaw(C.walec(2.25, -1, 8), "+Y", (x, yp - 2, z)))
        return [Detal(c.nazwa, w, c.grupa, "al_katownik", "R4", "kątowniki jarzma 1,5\" × 1\" (odcinki 30 mm): k1 – płyta X ↔ "
                      "płytka pozioma, k2 – płytka pozioma ↔ płytka pionowa")]

    def nakretka_x(self, c, b):
        """Blok antyluzowy Tr8 (HW1021GC) czołem do przedniej ściany pionowej płytki jarzma; 2 × M5 od tyłu płytki,
        nakrętki samokontrujące w gniazdach bloku (przegląd W7)."""
        MB, P = self.MB, self.P
        tx = (b.xmin + b.xmax) / 2
        ys, zs = self.by + MB.SRUBA_X_DY, MB.BELKA_ZC
        zj, zt, yn, yp = self._geom_jarzma(tx)
        t = P.GRUBOSC_PLYTY
        # lokalne X (34) → Z, lokalne Y (oś Tr8) → X, lokalne Z (czoło z pogłębieniami) → +Y
        blok = C.przestaw(C.blok_antyluzowy(), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), (tx, ys, zs))
        for (dx, z) in MB.KNX_OTW:
            pol = C.Polaczenie(5, t + MB.BLOK[2], "7380", "gniazdo", gniazdo=t + MB.BLOK[2] - 5.0)
            # rowek="X": sześciokąt nakrętki obrócony jak gniazdo bloku
            self.Z.polaczenie("jarzmo_X", c.grupa, pol, "-Y", (tx + dx, yn + t, z), bom="N4", rowek="X")
        return [Detal(c.nazwa, blok, c.grupa, "pom_zloty", "N4", "blok nakrętki antyluzowej Tr8x8 (OpenBuilds/Rat Rig "
                      "HW1021GC) 34 × 33 × 12, 2 × M5, gniazda na nakrętki")]

    def stol_z(self, c, b):
        MB = self.MB
        tx = (b.xmin + b.xmax) / 2
        yb = b.ymax                         # przylga do płyty X
        zs0, zs1 = b.zmin, b.zmax
        podst = C.pudlo(tx - 30, tx + 30, yb - 8, yb, zs0, zs1)
        px = self.pr.plyty["plyta_wozka_X"]
        for o in px.otwory:
            if "stół Z" in o.opis:
                podst = podst.cut(C.ustaw(C.walec(2.5, -1, 10), "-Y", (tx - px.w / 2 + o.x, yb + 1, MB.PX_Z[0] + o.y)))
        bloki = C.pudlo(tx - 30, tx + 30, yb - 32, yb - 8, zs0, zs0 + 18).union(
            C.pudlo(tx - 30, tx + 30, yb - 32, yb - 8, zs1 - 18, zs1))
        # gwinty M3 krańcówki Z w boku górnego bloku (położenie z Z_BAZA – patrz _dodatki)
        z_t = MB.Z_BAZA + MB.WYSIEG_FREZU + MB.Z_NAKRETKA + 120.0 + 3.5
        for xl in (5.15, 14.65):
            bloki = bloki.cut(C.ustaw(C.walec(1.5, -1, 8), "-X", (tx + 31, self.by + MB.ZSLIDE_Y[0] + 12.0, z_t + xl)))
        prety = C.zlacz([C.walec(6.0, zs0 + 18, zs1 - 18).translate((tx + dx, yb - 20, 0)) for dx in (-20, 20)])
        sruba = C.walec(8.0, zs0 + 10, zs1 - 4).translate((tx, yb - 20, 0))
        return [Detal(c.nazwa, podst.union(bloki), c.grupa, "al_plyta", "N10", "stół Z SFU1605 skok 100 – korpus Al "
                      "(płyta tylna, bloki łożysk)"),
                Detal(c.nazwa + "_prowadnice", prety, c.grupa, "stal_lozysk", "N10", "2 wałki prowadzące Ø12 h6"),
                Detal(c.nazwa + "_sruba_kulowa", sruba, c.grupa, "stal_nierdz", "N10", "śruba kulowa SFU1605")]

    def silnik_z(self, c, b):
        tx, yc = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        P = self.P
        return self._silnik(c.nazwa, c.grupa, "-Z", (tx, yc, b.zmin), 90.0, bom="N9b", dl=P.SILNIK_Z_DL,
                            opis=f"{P.SILNIK_Z} 42,3 × {P.SILNIK_Z_DL:g} z hamulcem rozwiernym 24 V "
                                 f"{P.HAMULEC_Z_T:g} N·m (W6)")

    # ---------------------------------------------------------- oś Z
    def uchwyt(self, c, b):
        MB = self.MB
        tx, ty = self.tx, self.ty
        z0, z1 = b.zmin, b.zmax
        y_sl = b.ymax                                   # przód wózka stołu Z
        y_tyl_pierscienia = ty + MB.UCHWYT_D / 2        # przylga obejmy do płytki dystansowej
        pier = C.tuleja(39.5, MB.UCHWYT_D / 2, z0, z1).translate((tx, ty, 0))
        pier = pier.cut(C.pudlo(tx - 50, tx + 50, y_tyl_pierscienia, ty + 60, z0 - 1, z1 + 1))
        kol = C.pudlo(tx - 45, tx + 45, y_tyl_pierscienia - 6, y_tyl_pierscienia, z0, z1)
        kol = kol.cut(C.walec(MB.UCHWYT_D / 2, z0 - 1, z1 + 1).translate((tx, ty, 0)))
        ucho = C.pudlo(tx - 12, tx + 12, ty - 39.5 - 12, ty - 35, z0 + 8, z1 - 8).cut(
            C.pudlo(tx - 1, tx + 1, ty - 60, ty - 30, z0 - 1, z1 + 1))
        obejma = pier.union(kol).union(ucho).cut(C.pudlo(tx - 1, tx + 1, ty - 60, ty - 30, z0 - 1, z1 + 1))
        dyst = C.pudlo(tx - 45, tx + 45, y_tyl_pierscienia, y_sl, z0 - 10, z1 + 10)
        sr_kol = [(tx + dx, z0 + dz) for dx in (-40, 40) for dz in (10, 30)]
        sr_dys = [(tx + dx, z) for dx in (-20, 20) for z in (z0 - 5, z1 + 5)]
        for (x, z) in sr_kol:
            obejma = obejma.cut(C.ustaw(C.walec(2.75, -1, 10), "+Y", (x, y_tyl_pierscienia - 8, z)))
            dyst = dyst.cut(C.ustaw(C.walec(2.75, -1, 30), "+Y", (x, y_tyl_pierscienia - 1, z)))
        stozek = C.obrot([(0, -0.01), (C.ZL[5]["dk10642"] / 2 + 0.21, -0.01), (0, C.ZL[5]["dk10642"] / 2 + 0.2)])
        for (x, z) in sr_dys:
            dyst = dyst.cut(C.ustaw(C.walec(2.75, -1, 30), "+Y", (x, y_tyl_pierscienia - 1, z)))
            dyst = dyst.cut(C.ustaw(stozek, "+Y", (x, y_tyl_pierscienia, z)))
        obejma = obejma.cut(C.ustaw(C.walec(2.75, -1, 30), "+X", (tx - 13, ty - 39.5 - 6, (z0 + z1) / 2)))
        out = [Detal(c.nazwa, obejma, c.grupa, "al_odlew", "W2", "obejma 65 mm z kołnierzem i uchem zaciskowym"),
               Detal(c.nazwa + "_dystans", dyst, c.grupa, "al_plyta", "R3", "płytka dystansowa 15 mm (2 × 1/4\" + "
                     "podkładki albo blok 15 mm) – osłona Ø90 mija korpus stołu Z")]
        nos = "uchwyt_65"
        for (x, z) in sr_kol:
            pol = C.Polaczenie(5, 6.0 + (y_sl - y_tyl_pierscienia), "4762", "nakretka", podkl_leb=True)
            self.Z.polaczenie(nos, c.grupa, pol, "+Y", (x, y_tyl_pierscienia - 6, z), bom="W2")
        for (x, z) in sr_dys:
            pol = C.Polaczenie(5, (y_sl - y_tyl_pierscienia), "10642", "gwint", gwint=8.0)
            self.Z.polaczenie(nos, c.grupa, pol, "+Y", (x, y_tyl_pierscienia, z), bom="N10")
        pol = C.Polaczenie(5, 24.0, "4762", "nakretka", podkl_leb=True)
        self.Z.polaczenie(nos, c.grupa, pol, "+X", (tx - 12, ty - 39.5 - 6, (z0 + z1) / 2), bom="W2")
        # wózek stołu Z (porusza się z frezarką)
        wz = C.pudlo(tx - 30, tx + 30, y_sl, y_sl + 8, z0 - 20, z1 + 20)
        for (x, z) in sr_dys:
            wz = wz.cut(C.ustaw(C.walec(2.5, -1, 10), "+Y", (x, y_sl - 1, z)))
        lozy = C.zlacz([C.tuleja(10.5, 6.0, z0 - 15, z1 + 15).translate((tx + dx, y_sl + 20 + 0, 0)) for dx in (-20, 20)]
                       + [C.walec(14.0, (z0 + z1) / 2 - 12, (z0 + z1) / 2 + 12).cut(C.walec(8.0, z0 - 30, z1 + 30))
                          .translate((tx, y_sl + 20, 0))])
        zderzak = C.pudlo(tx + 30, tx + 36.4, y_sl, y_sl + 4, z1 + 14, z1 + 20)     # trafia tylko w rolkę krańcówki Z
        out += [Detal("stol_Z_SFU1605_wozek", wz.union(zderzak), c.grupa, "al_plyta", "N10",
                      "wózek stołu Z z zderzakiem krańcówki Z 6,4 × 4 × 6 "
                      "(faza 45° od góry – najazd na rolkę; propozycja)"),
                Detal("stol_Z_SFU1605_lozyska", lozy, c.grupa, "stal_lozysk", "N10", "łożyska liniowe i nakrętka kulowa")]
        return out

    def frezarka(self, c, b):
        tx, ty = self.tx, self.ty
        z0 = b.zmin
        r = (b.xmax - b.xmin) / 2
        korpus = C.obrot([(0, z0), (r - 1.0, z0), (r, z0 + 1.0), (r, z0 + 150), (0, z0 + 150)])
        for k in range(12):
            korpus = korpus.cut(C.pudlo(-1.2, 1.2, r - 1.5, r + 1, z0 + 110, z0 + 145)
                                .rotate((0, 0, 0), (0, 0, 1), 30 * k))
        pokr = C.obrot([(0, z0 + 150), (r, z0 + 150), (r, z0 + 185), (r - 6, z0 + 196), (0, z0 + 198)])
        pokr = pokr.union(C.walec(9.0, z0 + 196, z0 + 200))
        wyl = C.pudlo(-6, 6, -r - 4, -r + 1, z0 + 120, z0 + 140)
        kabel = C.walec(5.5, z0 + 170, z0 + 182).rotate((0, 0, 0), (1, 0, 0), 0).translate((0, -r + 8, 0))
        return [Detal(c.nazwa, korpus.translate((tx, ty, 0)), c.grupa, "frezarka_al", "W1",
                      "frezarka 1,25 KM – korpus Ø65 (w obejmie), kształt przybliżony"),
                Detal(c.nazwa + "_pokrywa", pokr.union(wyl).union(kabel).translate((tx, ty, 0)), c.grupa, "frezarka_tw", "W1",
                      "pokrywa z pokrętłem obrotów, włącznik, wyjście przewodu")]

    def tulejka(self, c, b):
        tx, ty = self.tx, self.ty
        w = C.szesciokat(22.0, b.zmin, b.zmin + 12).union(C.walec(9.0, b.zmin + 12, b.zmax)).translate((tx, ty, 0))
        w = w.cut(C.walec(3.0, b.zmin - 1, b.zmin + 13).translate((tx, ty, 0)))
        return [Detal(c.nazwa, w, c.grupa, "stal_ocynk", "W1", "nakrętka tulejki zaciskowej 1/4\" (6,35) – tulejka 6 mm")]

    def frez(self, c, b):
        tx, ty = self.tx, self.ty
        w = C.walec(3.0, b.zmin + 6, b.zmax).union(C.obrot([(0, b.zmin), (2.6, b.zmin + 0.8), (3.2, b.zmin + 6),
                                                         (0, b.zmin + 6)])).translate((tx, ty, 0))
        return [Detal(c.nazwa, w, c.grupa, "diament", "W3", "frez diamentowy lutowany, trzpień 6 mm")]

    def oslona(self, c, b):
        MB = self.MB
        tx, ty = self.tx, self.ty
        z0, z1 = b.zmin, b.zmax
        R = MB.OSLONA_R
        zs = min(z0 + 15.0, z1 - 1)
        oslona = C.tuleja(R, R - 3, zs, z1).union(C.tuleja(R, MB.UCHWYT_D / 2 + 0.5, z1 - 3, z1)).translate((tx, ty, 0))
        szcz = C.tuleja(R - 0.5, R - 2.5, z0, zs).translate((tx, ty, 0))
        return [Detal(c.nazwa, oslona, c.grupa, "pc_oslona", "W4", "osłona odciągu 65 mm"),
                Detal(c.nazwa + "_szczotka", szcz, c.grupa, "szczotka", "W4", "szczotka 15 mm")]

    def krociec(self, c, b):
        """Króciec Ø32: krótki odcinek z osłony (pod obejmą), kolano na zewnątrz, pion. Prosty pion z modelu uproszczonego
        przecinał pierścień obejmy o 1,6 mm (para krociec–uchwyt była tam dozwolona – model 1:1 to wykrył)."""
        tx, ty = self.tx, self.ty
        xc, yc = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        dx, dy = xc - tx, yc - ty
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        d2 = 39.5 + 16.0 + 6.5                       # oś pionu: pierścień obejmy R39,5 + rura R16 + 6,5 luzu
        z0, z1 = b.zmin, b.zmax
        z_ob = self._z_obejmy - 15.0                 # koniec kolana 15 mm pod obejmą
        pts = [(xc, yc, z0), (xc, yc, z_ob - 25.0), (tx + ux * d2, ty + uy * d2, z_ob), (tx + ux * d2, ty + uy * d2, z1)]
        w = C.rura_lamana(pts, 16.0, 14.0)
        self.krociec_wylot = pts[-1]                  # wylot pod wąż odkurzacza (wąż poza modelem, docs/05)
        return [Detal(c.nazwa, w, c.grupa, "pvc", "W4", "króciec odciągu Ø32 z kolanem (wąż 1¼\") – omija obejmę")]

    def sonda_cz(self, c, b):
        mat = {"sonda_trzpien": "stal_nierdz", "sonda_stopka": "stal_ocynk"}.get(c.nazwa, "al_plyta")
        bom = {"sonda_trzpien": "S1"}.get(c.nazwa, "S1–S5")
        return [Detal(c.nazwa, c.bryla, c.grupa, mat, bom, "sonda (bryła z modelu: rysunki wspornik_sondy, ramie_sondy)")]

    def gx16(self, c, b):
        xc, zc = (b.xmin + b.xmax) / 2, (b.zmin + b.zmax) / 2
        w = C.ustaw(C.walec(8.0, 0, 18).union(C.szesciokat(19, 18, 21)), "+Y", (xc, b.ymin, zc))
        return [Detal(c.nazwa, w, c.grupa, "stal_nierdz", "E8", "gniazdo GX16-4 (krążek / sonda / wtyk pracy)")]

    def material(self, c, b):
        return [Detal(c.nazwa, c.bryla, c.grupa, "drewno", "", "materiał")]

    def krazek(self, c, b):
        return [Detal(c.nazwa, c.bryla, c.grupa, "stal_nierdz", "", "krążek NC")]

    # ---------------------------------------------------------- dodatki (krańcówka Z)
    def _dodatki(self):
        out = []
        for (n, w, g, opis) in getattr(self, "krancowki", []):
            pom = "wspornik" in n or "podkladka" in n
            out.append(Detal(n, w, g, "al_katownik" if pom else "pcb_ziel", "R4" if pom else "E5",
                             opis, {} if pom else {"krańcówka mechaniczna (E5)": 1}, "krańcówki"))
        self.krancowki = []
        if getattr(self, "_krancowka_z_dane", None) and self.tz is not None:
            tx, bpx = self._krancowka_z_dane
            MB = self.MB
            y_sl = self.by + MB.ZSLIDE_Y[0]
            z_zd = MB.Z_BAZA + MB.WYSIEG_FREZU + MB.Z_NAKRETKA + 100.0 + 20.0     # góra zderzaka przy tz = Z_BAZA
            z_t = z_zd + 3.5                   # spód korpusu: rolka (lokalnie x −3,5..1,5) tuż nad zderzakiem
            off = (tx + 30.0, y_sl + 15.0, z_t)
            # lokalne X → +Z, Y → −Y (dźwignia do przodu), Z → +X; korpus na boku górnego bloku stołu (X = tx + 30)
            w = C.przestaw(C.mikrolacznik(), ((0, 0, 1), (0, -1, 0), (1, 0, 0)), off)
            for xl in (5.15, 14.65):
                pol = C.Polaczenie(3, 6.4, "4762", "gwint", gwint=6.0, L=12)
                self.Z.polaczenie("krancowka_Z", "wozek_x", pol, "-X", (tx + 36.4, y_sl + 12.0, z_t + xl), bom="E5")
            self._otwory_krancowki_z = [(tx + 30.0, y_sl + 12.0, z_t + xl) for xl in (5.15, 14.65)]
            out.append(Detal("krancowka_Z", w, "wozek_x", "pcb_ziel", "E5", "krańcówka Z (bazowanie +Z) – rolka na "
                             "występie wózka stołu Z", {"krańcówka mechaniczna (E5)": 1}, "krańcówki"))
            self._krancowka_z_dane = None
        return out

    # ---------------------------------------------------------- otoczenie i akcesoria (tylko beton, z model.zloz)
    def posadzka_cz(self, c, b):
        return [Detal(c.nazwa, c.bryla, c.grupa, "posadzka", "",
                      "posadzka betonowa – płaszczyzna odniesienia Z = 0 (nierówności poza modelem; stopki z "
                      "regulacją 25–60 mm, przyjęto 35 mm)")]

    def balast_cz(self, c, b):
        return [Detal(c.nazwa, c.bryla, c.grupa, "balast", "P2",
                      "worek piasku 25 lb przewieszony przez poprzeczkę na zewnątrz ramy (docs/15 rozdz. 2)",
                      {"worek piasku 25 lb (P2)": 1})]

    def czujnik_dl(self, c, b):
        MB = self.MB
        xc, yc = (b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2
        if c.nazwa.endswith("_wspornik"):
            xf = -(MB.RAIL_X - 10.0 - MB.WSP_DYST - MB.WSP_T)     # lico pionu od strony maszyny (jak wspornik_stopki)
            w = c.bryla
            for dy in (-6.0, 6.0):
                w = w.cut(C.ustaw(C.walec(1.7, -1, MB.WSP_T + 2), "-X", (xf, yc + dy, MB.WSP_OTW_Z)))
                pol = C.Polaczenie(3, MB.WSP_T + MB.WSP_DYST, "7380", "T")
                self.Z.polaczenie(c.nazwa, c.grupa, pol, "-X", (xf, yc + dy, MB.WSP_OTW_Z), rowek="Y")
                tul = C.ustaw(pakiet_dystansu(MB.WSP_DYST), "-X", (xf - MB.WSP_T, yc + dy, MB.WSP_OTW_Z))
                self.Z.dodaj("tulejki_" + c.nazwa, c.grupa, "al_katownik", "R10", [tul],
                             {"tulejka Al Ø10 × 4 (dystans wspornika)": 1, "podkładka M5 ISO 7089": 1})
            return [Detal(c.nazwa, w, c.grupa, "al_katownik", "S2",
                          "wspornik czujnika długości (rysunek cad/czujnik_dlugosci.py, DXF)")]
        if c.nazwa.endswith("_korpus"):
            # z boku +Y (1 mm od półki wspornika), nie od +X: od strony pola omiata osłona przy skrawaniu
            # w marginesie, a czujnik ma tam tylko 3 mm prześwitu (geometria.akcesoria_bilans)
            y0 = yc + 10.0 + 1.0
            sw = C.pudlo(xc - 8, xc + MB.CZUJNIK_DL_R, y0, y0 + 6, b.zmin, b.zmin + 10)
            return [Detal(c.nazwa, c.bryla, c.grupa, "stal_nierdz", "S2",
                          "korpus czujnika z tulejką brąz 6×10×10 (rysunek cad/czujnik_dlugosci.py)"),
                    Detal("czujnik_dlugosci_mikrolacznik", sw, c.grupa, "pcb_ziel", "S5",
                          "mikrołącznik BL pod tłoczkiem (docs/13, docs/16) – położenie przybliżone, aktuator "
                          "trasować po zbudowaniu czujnika")]
        mat, bom, opis = {"_tloczek": ("stal_nierdz", "S1", "tłoczek Ø6 h6 czujnika długości"),
                          "_kapturek": ("stal_ocynk", "S1", "kapturek tłoczka – frez dotyka jego wierzchu")}.get(
                              c.nazwa[len("czujnik_dlugosci"):], ("stal_nierdz", "S1–S5", "czujnik długości"))
        return [Detal(c.nazwa, c.bryla, c.grupa, mat, bom, opis)]

    def podkladka_odn(self, c, b):
        return [Detal(c.nazwa, c.bryla, c.grupa, "stal_nierdz", "S6",
                      "podkładka odniesienia: trzpień wzorcowy Ø6 czołem do góry, wierzch 8 mm nad posadzką")]

    def podkladka_wsp(self, c, b):
        MB = self.MB
        yc = (b.ymin + b.ymax) / 2
        xf = MB.RAIL_X - 10.0 - MB.WSP_DYST - MB.WSP_T
        w = c.bryla
        for dy in (-6.0, 6.0):
            w = w.cut(C.ustaw(C.walec(1.7, -1, MB.WSP_T + 2), "+X", (xf, yc + dy, MB.WSP_OTW_Z)))
            pol = C.Polaczenie(3, MB.WSP_T + MB.WSP_DYST, "7380", "T")
            self.Z.polaczenie(c.nazwa, c.grupa, pol, "+X", (xf, yc + dy, MB.WSP_OTW_Z), rowek="Y")
            tul = C.ustaw(pakiet_dystansu(MB.WSP_DYST), "+X", (xf + MB.WSP_T, yc + dy, MB.WSP_OTW_Z))
            self.Z.dodaj("tulejki_" + c.nazwa, c.grupa, "al_katownik", "R10", [tul],
                         {"tulejka Al Ø10 × 4 (dystans wspornika)": 1, "podkładka M5 ISO 7089": 1})
        return [Detal(c.nazwa, w, c.grupa, "al_katownik", "S6", "wspornik podkładki odniesienia do szyny Y")]

    def wzorzec_cz(self, c, b):
        return [Detal(c.nazwa, c.bryla, c.grupa, "stal_ocynk", "S7",
                      "wzorzec poślizgu na posadzce (kostka stalowa, przyklejona taśmą VHB – warstwa kleju "
                      "poza modelem)")]

    # ---------------------------------------------------------- skrzynka sterownika (docs/13, BOM E14)
    def skrzynka(self):
        S = SKRZYNKA_BETON if self.pr.nazwa == "beton" else SKRZYNKA
        x0, y0 = S["x0"], S["y0"]
        X, Y, Z = S["wym"]
        t = 2.5
        korp = C.pudlo(x0, x0 + X, y0, y0 + Y, 0, Z - 5).cut(C.pudlo(x0 + t, x0 + X - t, y0 + t, y0 + Y - t, t, Z))
        pok = C.pudlo(x0, x0 + X, y0, y0 + Y, Z - 5, Z).cut(C.pudlo(x0 + t, x0 + X - t, y0 + t, y0 + Y - t, Z - 6, Z - t))
        pok = pok.cut(C.walec(11.25, Z - 6, Z + 1).translate(S["estop"] + (0,)))
        for g in S["dlawnice"]:
            korp = korp.cut(C.ustaw(C.walec(6.25, -1, 5), "+X", (x0 - 1, g[0], g[2] if len(g) > 2 else S["z_dlawnic"])))
        for p in S["przyciski"]:
            pok = pok.cut(C.walec(11.25, Z - 6, Z + 1).translate((p[0], S["estop"][1], 0)))
        out = [Detal("skrzynka_korpus", korp, "rama", "abs_skrzynka", "E14", f"puszka ABS {X:.0f} × {Y:.0f} × {Z:.0f}"),
               Detal("skrzynka_pokrywa", pok, "rama", "abs_skrzynka", "E14",
                     "pokrywa z otworami Ø22,5 na E-stop, START, STOP i przełącznik PRACA/POMIAR")]
        px, py = S["zasilacz"]
        out.append(Detal("skrzynka_zasilacz_LRS-150-24", C.pudlo(px, px + 159, py, py + 97, t, t + 30), "rama", "stal_perf",
                         "E2", "Mean Well LRS-150-24 (159 × 97 × 30), 24 V 6,5 A"))
        sx, sy = S["skr"]
        plyt = C.pudlo(sx, sx + 85, sy, sy + 56, t + 8, t + 9.6)
        elem = C.zlacz([C.pudlo(sx + 6 + 19 * i, sx + 20 + 19 * i, sy + 8, sy + 28, t + 9.6, t + 21) for i in range(4)]
                       + [C.walec(2.5, t, t + 8).translate((sx + dx, sy + dy, 0)) for dx in (4, 81) for dy in (4, 52)])
        out.append(Detal("skrzynka_SKR_Pico", plyt, "rama", "pcb", "E1", "BTT SKR Pico 85 × 56 (grblHAL), 4 × TMC2209"))
        out.append(Detal("skrzynka_SKR_Pico_elementy", elem, "rama", "al_silnik", "E1", "radiatory sterowników, tuleje"))
        lx, ly = S["listwa"]
        out.append(Detal("skrzynka_listwa_zaciskowa", C.zlacz([C.pudlo(lx + 8.5 * i, lx + 8.5 * i + 8, ly, ly + 30, t,
                                                                         t + 18) for i in range(10)]),
                         "rama", "tw_biale", "E15", "złączki 10 tor (24 V, GND, łańcuch E-stop → S_stow → przekaźnik)"))
        # szyna DIN pod K1/K2, stycznik K1 z blokiem LADN11 i przekaźnik zaniku sieci K2 (docs/13)
        kx, ky = S["k1"]
        out.append(Detal("skrzynka_szyna_DIN", C.pudlo(kx - 5, kx + 95, ky - 5, ky + 82, t, t + 2.5), "rama",
                         "stal_ocynk", "E15", "szyna DIN 35 mm pod K1 i K2"))
        out.append(Detal("skrzynka_K1_stycznik", C.pudlo(kx, kx + 45, ky, ky + 77, t + 2.5, t + 88.5), "rama",
                         "tw_czarne", "E7", "K1 stycznik Schneider LC1D09BD (cewka 24 V DC) na szynie DIN – "
                         "gabaryt katalogowy"))
        out.append(Detal("skrzynka_K1a_LADN11", C.pudlo(kx, kx + 45, ky, ky + 77, t + 88.5, t + 100), "rama",
                         "tw_biale", "E17", "K1a blok pomocniczy LADN11 (53-54 NO do wejścia E-stop grblHAL)"))
        k2x, k2y = S["k2"]
        out.append(Detal("skrzynka_K2_przekaznik", C.pudlo(k2x, k2x + 27, k2y, k2y + 42, t + 2.5, t + 43.5), "rama",
                         "tw_czarne", "E9", "K2 przekaźnik zaniku sieci TE KUP-11A55 w gnieździe DIN – gabaryt "
                         "przybliżony"))
        fx, fy = S["bezpieczniki"]
        out.append(Detal("skrzynka_bezpieczniki_F1_F2", C.zlacz([C.pudlo(fx + 25 * i, fx + 25 * i + 20, fy, fy + 25,
                                                                          t, t + 20) for i in range(2)]),
                         "rama", "tw_czarne", "E15", "oprawki bezpieczników F1 T 1 A (K1) i F2 T 0,5 A (hamulec Z)"))
        qx, qy = S["q1"]
        out.append(Detal("skrzynka_gniazdo_Q1", C.pudlo(qx, qx + 27, qy, qy + 40, t + 5, t + 35), "rama", "tw_czarne",
                         "E13", "Q1 gniazdo IEC C14 z wyłącznikiem głównym i bezpiecznikiem (ścianka +X)"))
        ey = S["estop"][1]
        for (bx, mat, bom, opis), nm in zip(S["przyciski"],
                                            ("skrzynka_START", "skrzynka_STOP", "skrzynka_przelacznik_SA1")):
            out.append(Detal(nm, C.walec(14, Z, Z + 10).union(C.walec(9, Z - 25, Z)).translate((bx, ey, 0)),
                             "rama", mat, bom, opis))
        ex, ey = S["estop"]
        out.append(Detal("skrzynka_E-stop", C.walec(20, Z, Z + 18).union(C.walec(14, Z - 38, Z)).translate((ex, ey, 0)),
                         "rama", "czerwony", "E4", "wyłącznik awaryjny grzybkowy, 2 styki NC (kanał 1 → cewka K1, "
                         "kanał 2 → wejście E-stop grblHAL przez K1a, docs/13)"))
        out.append(Detal("skrzynka_E-stop_tabliczka", C.tuleja(30, 11.5, Z, Z + 1.5).translate((ex, ey, 0)), "rama", "zolty",
                         "E4", "tabliczka E-stop"))
        dl = []
        for g in S["dlawnice"]:
            dl.append(C.ustaw(C.dlawnica_pg7(), "-X", (x0, g[0], g[2] if len(g) > 2 else S["z_dlawnic"])))
        bd = S.get("bom_dlawnic", "E8")
        out.append(Detal("skrzynka_dlawnice", C.zlacz(dl), "rama", "tw_czarne", bd,
                         f"{len(S['dlawnice'])} × dławnica PG7", {f"dławnica PG7 ({bd})": len(S["dlawnice"])}))
        rx, ry, rz = S["przekaznik"]
        prz = C.pudlo(rx, rx + 140, ry, ry + 75, 0, rz)
        for i in range(4):
            prz = prz.union(C.pudlo(rx + 10 + 32 * i, rx + 36 + 32 * i, ry + 20, ry + 55, rz, rz + 2))
        out.append(Detal("przekaznik_IoT", prz, "rama", "tw_czarne", "E3", "IoT Power Relay (~140 × 75 × 55, wymiar "
                         "przybliżony): wejście 3–48 V DC, gniazda: normally OFF – frezarka, always ON – odkurzacz"))
        return out


# ------------------------------------------------------------------ skrzynka i przewody (propozycja, układ ramy)
SKRZYNKA = dict(x0=450.0, y0=-640.0, wym=(300.0, 200.0, 130.0), z_dlawnic=80.0,
                dlawnice=[(-628.0 + 21 * i, n) for i, n in enumerate(
                    ["silnik Y L", "silnik Y R", "pętla bramy (X, Z, krańcówki, sonda)", "krańcówka Y L",
                     "krańcówka Y R", "rezerwa", "rezerwa", "24 V do przekaźnika"])],
                zasilacz=(462.0, -632.0), skr=(635.0, -625.0), listwa=(575.0, -530.0),
                k1=(470.0, -530.0), k2=(525.0, -530.0), bezpieczniki=(670.0, -530.0), q1=(720.0, -610.0),
                estop=(660.0, -500.0), przekaznik=(460.0, -430.0, 55.0),
                przyciski=[(490.0, "zielony", "E10", "SB1 przycisk START (zielony, NO) – załącza K1 (docs/13)"),
                           (530.0, "czerwony", "E10", "SB2 przycisk STOP (czerwony, NC) – w łańcuchu cewki K1"),
                           (570.0, "tw_czarne", "E11", "SA1 przełącznik PRACA/POMIAR (bloki E11 + E16)")])


def trasy_przewodow(det: list, D: Detalizator, polozenia_skrajne=None):
    """Trasy przewodów w położeniu odniesienia. Zwraca listę dict(nazwa, mat, r, punkty, od, do, bom, uwagi, dl_m)."""
    if getattr(D, "prowadniki", False):
        return _trasy_prowadniki(det, D)
    M, P = D.MB, D.P
    S = SKRZYNKA
    bb = {d.nazwa: _bb(d.bryla) for d in det}

    def srodek(n):
        b = bb[n]
        return ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2)
    by, tx, ty = D.by, D.tx, D.ty
    gl = {n: (S["x0"] - 16, y, S["z_dlawnic"]) for (y, n) in S["dlawnice"]}
    T = []
    # punkt wejścia pętli na bramę: górny tylny narożnik prawej płyty wózka Y (zewn.)
    xo = M.PY_X_IN + P.GRUBOSC_PLYTY
    pb = (xo + 6, by + 60, M.PY_Z[1] - 6)
    # punkt pętli wózka X: nad prawą płytą → nad silnikiem Z
    pz = srodek("silnik_Z")
    pz_top = (pz[0], pz[1], bb["silnik_Z"].zmax + 10)

    def pętla_bramy(p_box):
        return C.luk(p_box, pb, 220.0, 14)

    def pętla_x(p_start):
        return C.luk(p_start, pz_top, 120.0, 14)
    p_brama_box = (S["x0"] - 30, gl["pętla bramy (X, Z, krańcówki, sonda)"][1], S["z_dlawnic"])
    A = [gl["pętla bramy (X, Z, krańcówki, sonda)"], p_brama_box] + pętla_bramy(p_brama_box)[1:]
    pR = (M.PY_X_IN - 4, by + 60, M.PY_Z[1] - 4)            # wewnątrz prawej płyty (przejście przez otwór/krawędź)
    B = [pb, (pb[0], pb[1], pb[2] + 30), (M.PY_X_IN - 10, by + 40, pb[2] + 30)] + pętla_x((M.PY_X_IN - 10, by + 40,
                                                                                         pb[2] + 30))[1:]

    def silnik(n):
        return srodek(n + "_zlacze")
    # silniki Y – po posadzce przed ramą do skrzynki
    for st in ("L", "R"):
        z = silnik(f"silnik_Y_{st}")
        g = gl[f"silnik Y {st}"]
        if st == "R":
            pts = [z, (z[0] + 12, z[1], z[2]), (z[0] + 20, z[1] - 40, 8), (g[0] - 20, z[1] - 40, 8), (g[0] - 20, g[1], g[2]), g]
        else:
            pts = [z, (z[0] - 12, z[1], z[2]), (z[0] - 20, z[1] - 40, 8), (g[0] - 20, z[1] - 40, 8),
                   (g[0] - 20, g[1], g[2]), g]
        T.append(dict(nazwa=f"przewod_silnik_Y_{st}", mat="przewod_silnik", r=2.6, punkty=pts, od=f"silnik Y {st}",
                      do=f"SKR Pico – sterownik {'Y' if st == 'L' else 'E (Y2)'}", bom="E6", trasa="po posadzce przed "
                      "ramą (osłona przejazdowa / taśma), dławnica"))
    # krańcówki Y: z płyty wózka Y po wewnętrznej ścianie płyty → pod rurą → do pętli bramy (L) / wprost (R)
    for st, s in (("L", -1), ("R", 1)):
        k = srodek(f"krancowka_Y_{st}")
        xo_s = s * (M.PY_X_IN + P.GRUBOSC_PLYTY)
        if st == "R":
            pts = [k, (k[0] + 6, k[1], k[2] + 20), (xo_s + 6, by + 60, M.PY_Z[1] - 6)]
        else:
            pts = [k, (k[0] - 6, k[1], k[2] + 20), (xo_s - 6, by + 60, M.PY_Z[1] - 6),
                   (-M.PY_X_IN + 4, by + 16, M.PY_Z[1] - 6), (-M.PY_X_IN + 4, by + 16, P.Z_BELKA[0] - 3),
                   (M.PY_X_IN - 4, by + 16, P.Z_BELKA[0] - 3), (M.PY_X_IN - 4, by + 60, M.PY_Z[1] - 4), pb]
        T.append(dict(nazwa=f"przewod_krancowka_Y_{st}", mat="przewod_sygnal", r=2.6, punkty=pts + A[::-1][1:],
                      od=f"krańcówka Y {st}", do="SKR Pico " + ("Y-STOP" if st == "L" else "E0-STOP (Y2)"), bom="E6",
                      trasa=("pod rurą belki (opaski), " if st == "L" else "") + "pętla bramy, dławnica"))
    # silnik X: złącze u góry → pętla bramy
    zx = silnik("silnik_X")
    T.append(dict(nazwa="przewod_silnik_X", mat="przewod_silnik", r=2.6, punkty=[zx, (zx[0], zx[1], pb[2] + 6),
                                                                              (pb[0] + 4, pb[1], pb[2] + 6)] + A[::-1][1:],
                  od="silnik X", do="SKR Pico – sterownik X", bom="E6", trasa="pętla bramy, dławnica"))
    kx = srodek("krancowka_X")
    T.append(dict(nazwa="przewod_krancowka_X", mat="przewod_sygnal", r=2.6,
                  punkty=[kx, (kx[0], kx[1], M.PY_Z[1] - 4), pR, pb] + A[::-1][1:], od="krańcówka X",
                  do="SKR Pico X-STOP", bom="E6", trasa="przez krawędź płyty R, pętla bramy"))
    # wózek X: silnik Z, krańcówka Z, sonda – pętla X + pętla bramy
    zz = silnik("silnik_Z")
    kz = srodek("krancowka_Z")
    for n, start, mat, do, uw in (
            ("przewod_silnik_Z", [zz, (zz[0], zz[1], pz_top[2])], "przewod_silnik", "SKR Pico – sterownik Z", ""),
            ("przewod_krancowka_Z", [kz, (kz[0] + 8, kz[1], kz[2]), (kz[0] + 8, kz[1], pz_top[2] - 4), pz_top],
             "przewod_sygnal", "SKR Pico Z-STOP", ""),
            ("przewod_sonda", [srodek("sonda_schowana" if "sonda_schowana" in bb else "sonda_ramie"),
                               (tx + 75, ty, bb["frezarka_RT0701C"].zmax), (tx + 30, by - 40, pz_top[2] - 10), pz_top],
             "przewod_sygnal", "SKR Pico probe GPIO22 + S_stow w łańcuchu 24 V", "3 żyły: trzpień NC + S_dep, S_stow")):
        T.append(dict(nazwa=n, mat=mat, r=2.6, punkty=start + B[::-1][1:] + A[::-1][1:], od=n.split("_", 1)[1].replace("_", " "),
                      do=do, bom="E6", trasa="pętla wózka X, pętla bramy, dławnica" + (f" ({uw})" if uw else "")))
    # przewód frezarki 230/120 V – osobno od sygnałowych, do gniazda „normally OFF” przekaźnika
    fz = bb["frezarka_RT0701C_pokrywa"]
    pf = (tx, ty - 26, fz.zmax - 20)
    rx, ry, rz = S["przekaznik"]
    gniazdo = (rx + 10 + 13, ry + 37, rz + 2)
    T.append(dict(nazwa="przewod_frezarka", mat="przewod_230", r=3.5,
                  punkty=[pf, (tx, ty - 40, fz.zmax + 20), (tx + 40, by - 20, pz_top[2] + 30)] + C.luk(
                      (tx + 40, by - 20, pz_top[2] + 30), (M.PY_X_IN + 20, by + 70, M.PY_Z[1] + 40), 140, 12)[1:] +
                  C.luk((M.PY_X_IN + 20, by + 70, M.PY_Z[1] + 40), (rx + 20, ry + 37, rz + 60), 160, 12)[1:] + [gniazdo],
                  od="frezarka (przewód fabryczny 2,5 m)", do="IoT Relay – gniazdo normally OFF", bom="W1",
                  trasa="osobna pętla nad sygnałowymi (230/120 V, nie w jednej osłonie z E6)"))
    T.append(dict(nazwa="przewod_24V_przekaznik", mat="przewod_24", r=2.0,
                  punkty=[gl["24 V do przekaźnika"], (gl["24 V do przekaźnika"][0] - 10, gl["24 V do przekaźnika"][1], 30),
                          (rx + 140 + 10, ry - 10, 30), (rx + 140 + 2, ry + 10, 30)], od="listwa: łańcuch E-stop → S_stow",
                  do="IoT Relay wejście „+/−” (− do FAN1/GPIO17)", bom="E7", trasa="w skrzynce i po posadzce"))
    T.append(dict(nazwa="przewod_siec_zasilacz", mat="przewod_230", r=3.5,
                  punkty=[(S["x0"] + S["wym"][0], S["y0"] + 20, 40), (S["x0"] + S["wym"][0] + 60, S["y0"] + 20, 40),
                          (S["x0"] + S["wym"][0] + 120, S["y0"] - 60, 4)], od="zasilacz LRS-150-24 (przez bezpiecznik)",
                  do="gniazdo sieciowe (z RCD)", bom="E7", trasa="osobna dławnica w ściance +X"))
    for t in T:
        t["dl_mod_m"] = C.dlugosc_trasy(t["punkty"]) / 1000
    return T


# ------------------------------------------------------------------ skrzynka betonu (prowadniki kablowe, docs/12)
# Po jednej dławnicy PG7 (BOM E8, 3–6,5 mm) na przewód – wspólna dławnica na kilka przewodów E6 nie uszczelnia.
# Dławnice na z = 100, ponad zasilaczem (sonda niżej: jej przewód wchodzi od dołu).
SKRZYNKA_BETON = dict(SKRZYNKA, z_dlawnic=100.0, bom_dlawnic="E8",
                      dlawnice=[(-628.0 + 21 * i, n, 100.0) for i, n in enumerate(
                          ["silnik Y L", "silnik Y R", "silnik X", "krańcówka X", "krańcówka Y L", "krańcówka Y R",
                           "silnik Z", "krańcówka Z", "24 V do przekaźnika"])] + [(-502.0, "sonda", 65.0)])


# ------------------------------------------------------------------ wiązki w prowadnikach kablowych (beton, P.PROWADNIKI)
def _wek(a, b):
    return tuple(q - p for p, q in zip(a, b))


def _norm(v):
    L = math.sqrt(sum(c * c for c in v))
    return tuple(c / L for c in v)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _obroc(v, t0, t1):
    """Obrót v o najmniejszy kąt przeprowadzający t0 w t1 (wzór Rodriguesa) – transport równoległy ramki wiązki."""
    k = _cross(t0, t1)
    s = math.sqrt(_dot(k, k))
    c = _dot(t0, t1)
    if s < 1e-9:
        return v
    k = tuple(x / s for x in k)
    kv = _cross(k, v)
    kkv = _dot(k, v)
    return tuple(v[i] * c + kv[i] * s + k[i] * kkv * (1 - c) for i in range(3))


def _ramki(pts, i_ref, u_ref, n_ref):
    """Ramka (u – bok, n – normalna) na każdym odcinku łamanej `pts`, przeniesiona transportem równoległym z odcinka
    i_ref w obie strony. W prowadniku: u = szerokość łańcucha, n = strona zewnętrzna łuku."""
    t = [_norm(_wek(a, b)) for a, b in zip(pts, pts[1:])]
    R = [None] * len(t)
    R[i_ref] = (u_ref, n_ref)
    for i in range(i_ref + 1, len(t)):
        R[i] = tuple(_obroc(v, t[i - 1], t[i]) for v in R[i - 1])
    for i in range(i_ref - 1, -1, -1):
        R[i] = tuple(_obroc(v, t[i + 1], t[i]) for v in R[i + 1])
    return t, R


def _rownolegla(pts, t, R, a, b):
    """Przewód w wiązce: łamana równoległa do osi wiązki, przesunięta o a·u + b·n; w załamaniach punkt przecięcia
    sąsiednich odcinków przesuniętych (dla transportu równoległego proste się przecinają)."""
    o = [tuple(a * u[k] + b * n[k] for k in range(3)) for (u, n) in R]
    out = [tuple(p + q for p, q in zip(pts[0], o[0]))]
    for i in range(1, len(pts) - 1):
        t0, t1 = t[i - 1], t[i]
        c = _dot(t0, t1)
        if c > 1 - 1e-9:
            out.append(tuple(p + q for p, q in zip(pts[i], o[i])))
            continue
        d = _wek(o[i - 1], o[i])                    # V + o0 + s·t0 = V + o1 + r·t1  =>  s·t0 − r·t1 = o1 − o0
        s = (_dot(d, t0) - c * _dot(d, t1)) / (1.0 - c * c)
        out.append(tuple(pts[i][k] + o[i - 1][k] + s * t0[k] for k in range(3)))
    out.append(tuple(p + q for p, q in zip(pts[-1], o[-1])))
    return out


# przekrój wiązek (docs/12): łańcuch X – jedna warstwa (bok = Y), łańcuch Y – dwie warstwy (bok = X, n = strona
# zewnętrzna łuku). Warstwa zewnętrzna A (5 przewodów, w tym frezarka Ø7) leży w odcinku górnym łańcucha Y nad
# łbami śrub języka złącza ruchomego, a w dolnym (przy złączu stałym) pod nakrętkami języka; warstwa wewnętrzna B
# (3 przewody) mieści się między nakrętkami / łbami (± PROW_OTW_B − 4,5). Wymiary: r 2,6 (E6), 3,5 (frezarka).
WIAZKA_X = {"przewod_frezarka": -11.0, "przewod_silnik_Z": -3.9, "przewod_krancowka_Z": 1.5, "przewod_sonda": 6.9}
WIAZKA_Y = {"przewod_frezarka": (-11.0, 3.6), "przewod_silnik_Z": (-4.3, 3.6), "przewod_krancowka_Z": (1.1, 3.6),
            "przewod_sonda": (6.5, 3.6), "przewod_silnik_X": (11.9, 3.6), "przewod_krancowka_X": (-4.3, -3.8),
            "przewod_krancowka_Y_R": (1.1, -3.8), "przewod_krancowka_Y_L": (6.5, -3.8)}
# zejście do skrzynki: 2 tory po posadzce między stopką (X ≤ 418) a dławnicami (X ≥ 434), warstwy od dołu;
# przewód, który odchodzi wcześniej (dławnica bliżej ramy), leży wyżej – jego pion nie przechodzi przez pozostałe
TORY_SKRZYNKI = {"przewod_silnik_X": (424.0, 0), "przewod_krancowka_Y_L": (424.0, 1), "przewod_silnik_Z": (424.0, 2),
                 "przewod_krancowka_Z": (424.0, 3), "przewod_krancowka_X": (429.4, 0), "przewod_krancowka_Y_R": (429.4, 1),
                 "przewod_sonda": (429.4, 2)}


def _trasy_prowadniki(det, D):
    """Trasy z prowadnikami kablowymi: wiązka głowicy (frezarka, silnik Z, krańcówka Z, sonda) z góry do złącza ruchomego
    łańcucha X, łańcuchem X do korytka, korytkiem do prawej płyty wózka Y; tam dołączają silnik X i krańcówki X, Y R,
    Y L (ta korytkiem za łańcuchem X), nad płytą na zewnątrz i w dół do złącza ruchomego łańcucha Y; łańcuchem Y na
    posadzkę i po posadzce do skrzynki (każdy przewód do własnej dławnicy, frezarka do gniazda przekaźnika)."""
    M = D.MB
    S = SKRZYNKA_BETON
    bb = {d.nazwa: _bb(d.bryla) for d in det}
    sr = lambda n: ((bb[n].xmin + bb[n].xmax) / 2, (bb[n].ymin + bb[n].ymax) / 2, (bb[n].zmin + bb[n].zmax) / 2)  # noqa
    by, tx, ty = D.by, D.tx, D.ty
    gl = {n: (S["x0"] - 16, y, z) for (y, n, z) in S["dlawnice"]}
    px, py = M.prowadnik_x(tx, by), M.prowadnik_y(by)

    # --- oś wiązki X: nad głowicą → za belkę → złącze ruchome → łańcuch X → korytko
    Zg, xg = 385.0, tx + 30.0                       # przejście nad silnikiem Z (wierzch 361)
    os_x = [(xg, by - 100.0, Zg), (xg, px["yc"], Zg), (xg, px["yc"], px["zg"])]
    os_x += [(u, px["yc"], z) for (u, z) in M.os_prowadnika(px, "X")]
    os_x += [(290.0, px["yc"], px["zd"])]
    i_ref = 3                                       # odcinek górny łańcucha X (od złącza do łuku, kierunek −X)
    tX, RX = _ramki(os_x, i_ref, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

    # --- oś wiązki Y: z korytka w górę, nad płytą R na zewnątrz, w dół przed wspornikiem, łańcuch Y, posadzka
    Zr = 205.0                                      # nad płytą wózka Y (wierzch 186,4)
    y_z = by + M.WSP_PY_Y[0] - 10.0                 # zejście 10 mm przed ramieniem wspornika ruchomego
    os_y = [(300.0, by + 80.0, px["zd"]), (300.0, by + 80.0, Zr), (372.0, by + 80.0, Zr), (372.0, by + 30.7, Zr),
            (372.0, y_z, Zr), (372.0, y_z, 100.0), (py["xc"], y_z, 100.0), (py["xc"], y_z, py["zg"])]
    j_ch = len(os_y)
    os_y += [(py["xc"], u, z) for (u, z) in M.os_prowadnika(py, "Y")]
    os_y += [(py["xc"], -393.0, py["zd"]), (py["xc"], -415.0, py["zd"])]
    tY, RY = _ramki(os_y, j_ch + 1, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    iy = {"RB0": 0, "RB1": 1, "RB2": 2, "RB2b": 3, "frez": len(os_y) - 2}

    def wX(n):
        return _rownolegla(os_x, tX, RX, WIAZKA_X[n], 0.0)

    def wY(n, od=0, do=None):
        p = _rownolegla(os_y, tY, RY, *WIAZKA_Y[n])
        return p[od:(len(p) if do is None else do + 1)]

    def do_skrzynki(n, p_kon):
        x_t, k = TORY_SKRZYNKI[n]
        z_t = 2.7 + 5.3 * k
        g = gl[NAZWA_DLAWNICY[n]]
        return [(x_t, -432.0, z_t), (x_t, g[1], z_t), (x_t, g[1], g[2]), g]

    T = []
    # --- głowica (wiązka X → Y)
    sz = bb["silnik_Z_zlacze"]
    kz = sr("krancowka_Z")
    so = sr("sonda_schowana" if "sonda_schowana" in bb else "sonda_ramie")
    fz = bb["frezarka_RT0701C_pokrywa"]
    starty = {
        "przewod_silnik_Z": [sr("silnik_Z_zlacze"), (sz.xmin + 8.0, sz.ymin - 6.0, sr("silnik_Z_zlacze")[2])],
        "przewod_krancowka_Z": [kz, (bb["krancowka_Z"].xmax + 5.0, kz[1], kz[2])],
        "przewod_sonda": [so, (tx + 75.0, so[1], so[2])],
        "przewod_frezarka": [(tx, ty - 26.0, fz.zmax - 20.0), (tx, fz.ymin - 8.0, fz.zmax + 20.0)],
    }
    for n, st in starty.items():
        x = wX(n)
        st = st + [(st[-1][0], st[-1][1], x[0][2]), x[0]]          # pion, potem poziomo do wiązki
        y = wY(n)
        if n == "przewod_frezarka":
            rx, ry, rz = S["przekaznik"]
            gn = (rx + 23.0, ry + 37.0, rz + 2.0)
            kon = y[:iy["frez"] + 1]
            kon += [(kon[-1][0], kon[-1][1], 75.0), (gn[0], kon[-1][1], 75.0), (gn[0], gn[1], 75.0), gn]
        else:
            kon = y + do_skrzynki(n, y[-1])
        T.append((n, st + x[1:] + kon))
    # --- silnik X: ze złącza na wierzchu silnika w górę do wiązki nad płytą R (wierzchołek RB2b)
    zx = sr("silnik_X_zlacze")
    y = wY("przewod_silnik_X", iy["RB2b"])
    T.append(("przewod_silnik_X", [zx, (zx[0], zx[1], y[0][2]), (y[0][0], zx[1], y[0][2]), y[0]] + y[1:] +
              do_skrzynki("przewod_silnik_X", y[-1])))
    # --- krańcówka X: z końca +X mikrołącznika w górę, nad wspornikiem krańcówki do wiązki (RB1)
    kx = sr("krancowka_X")
    y = wY("przewod_krancowka_X", iy["RB1"])
    xk = bb["krancowka_X"].xmax + 4.5
    T.append(("przewod_krancowka_X", [kx, (xk, kx[1], kx[2]), (xk, kx[1], y[0][2]), y[0]] + y[1:] +
              do_skrzynki("przewod_krancowka_X", y[-1])))
    # --- krańcówka Y R: w górę przy zewnętrznej ścianie płyty R do wiązki (RB2)
    k = sr("krancowka_Y_R")
    y = wY("przewod_krancowka_Y_R", iy["RB2"])
    T.append(("przewod_krancowka_Y_R", [k, (k[0] + 6.0, k[1], k[2] + 20.0), (y[0][0], k[1], k[2] + 20.0),
                                        (y[0][0], y[0][1], k[2] + 20.0), y[0]] + y[1:] +
              do_skrzynki("przewod_krancowka_Y_R", y[-1])))
    # --- krańcówka Y L: nad szyną Y L za płytą, korytkiem za łańcuchem X do wiązki (RB0)
    k = sr("krancowka_Y_L")
    y = wY("przewod_krancowka_Y_L")
    yt = by + M.KORYTKO_Y[1] - 3.0                 # pas półki korytka za łańcuchem X (Y − oś belki 99,8)
    zt = M.KORYTKO_Z[0] + M.KAT_T + 2.6
    yt2 = by + M.KORYTKO_Y[1] + 4.2
    T.append(("przewod_krancowka_Y_L", [k, (k[0] - 6.0, k[1], k[2] + 20.0), (k[0] - 6.0, k[1], 100.0),
                                        (k[0] - 6.0, yt2, 100.0), (-330.0, yt2, 100.0), (-330.0, yt2, zt),
                                        (-330.0, yt, zt), (290.0, yt, zt)] + y +
              do_skrzynki("przewod_krancowka_Y_L", y[-1])))
    out = _trasy_posadzka(bb, S, gl, sr)
    opis = {"przewod_frezarka": ("frezarka (przewód fabryczny 2,5 m)", "IoT Relay – gniazdo normally OFF", "W1",
                                 "przewod_230", 3.5, ["frezarka_RT0701C", "przekaznik_IoT"]),
            "przewod_silnik_Z": ("silnik Z", "SKR Pico – sterownik Z", "E6", "przewod_silnik", 2.6, ["silnik_Z"]),
            "przewod_krancowka_Z": ("krańcówka Z", "SKR Pico Z-STOP", "E6", "przewod_sygnal", 2.6,
                                    ["krancowka_Z", "sruby_krancowka_Z"]),
            "przewod_sonda": ("sonda", "SKR Pico probe GPIO22 + S_stow w łańcuchu 24 V", "E6", "przewod_sygnal", 2.6,
                              ["sonda_"]),
            "przewod_silnik_X": ("silnik X", "SKR Pico – sterownik X", "E6", "przewod_silnik", 2.6, ["silnik_X"]),
            "przewod_krancowka_X": ("krańcówka X", "SKR Pico X-STOP", "E6", "przewod_sygnal", 2.6, ["krancowka_X"]),
            "przewod_krancowka_Y_R": ("krańcówka Y R", "SKR Pico E0-STOP (Y2)", "E6", "przewod_sygnal", 2.6,
                                      ["krancowka_Y_R", "krancowka_podkladka_Y_R"]),
            "przewod_krancowka_Y_L": ("krańcówka Y L", "SKR Pico Y-STOP", "E6", "przewod_sygnal", 2.6,
                                      ["krancowka_Y_L", "krancowka_podkladka_Y_L"])}
    for n, pts in T:
        od, do, bom, mat, r, styk = opis[n]
        if n != "przewod_frezarka":
            styk = styk + ["skrzynka_dlawnice"]
        przez = "łańcuch X i Y" if n in WIAZKA_X else "łańcuch Y"
        out.append(dict(nazwa=n, rodzaj="przewod", mat=mat, r=r, punkty=_bez_powtorzen(pts), od=od, do=do, bom=bom,
                        styk=styk, trasa=f"{przez}, po posadzce do " + ("gniazda przekaźnika (w łańcuchach obok E6 – "
                                                                         "E6 ekranowane; przegroda w łańcuchu "
                                                                         "NIEZWERYFIKOWANE)" if n == "przewod_frezarka"
                                                                         else "własnej dławnicy")))
    for t in out:
        t["dl_mod_m"] = C.dlugosc_trasy(t["punkty"]) / 1000
    return out


def _trasy_posadzka(bb, S, gl, sr):
    """Przewody poza prowadnikami: silniki Y po posadzce przed ramą, 24 V do przekaźnika, sieć do zasilacza."""
    T = []
    rx, ry, _ = S["przekaznik"]
    # --- silniki Y: po posadzce przed ramą do własnych dławnic
    for st in ("L", "R"):
        z = sr(f"silnik_Y_{st}_zlacze")
        g = gl[f"silnik Y {st}"]
        s = -1 if st == "L" else 1
        xa, ya = z[0] + s * 20, z[1] - 40
        pts = [z, (z[0] + s * 12, z[1], z[2]), (xa, ya, 8)]
        # worek balastu przed poprzeczką leży na posadzce – przewód obchodzi go od przodu (15 mm odstępu)
        for k, w in bb.items():
            if k.startswith("balast_") and w.ymin - 3 <= ya <= w.ymax + 3 and \
                    min(xa, g[0] - 20) < w.xmax + 3 and max(xa, g[0] - 20) > w.xmin - 3:
                ya = w.ymin - 15.0
                pts.append((xa, ya, 8))
        pts += [(g[0] - 20, ya, 8), (g[0] - 20, g[1], g[2]), g]
        T.append(dict(nazwa=f"przewod_silnik_Y_{st}", rodzaj="przewod", mat="przewod_silnik", r=2.6, punkty=pts,
                      od=f"silnik Y {st}", do=f"SKR Pico – sterownik {'Y' if st == 'L' else 'E (Y2)'}", bom="E6",
                      trasa="po posadzce przed ramą i przed workiem balastu (osłona przejazdowa / taśma), dławnica",
                      styk=[f"silnik_Y_{st}", "skrzynka_dlawnice"]))
    # --- 24 V do przekaźnika: z dławnicy między skrzynką a przekaźnikiem (nie przez ściankę skrzynki)
    g = gl["24 V do przekaźnika"]
    y_m = (S["y0"] + S["wym"][1] + ry) / 2
    T.append(dict(nazwa="przewod_24V_przekaznik", rodzaj="przewod", mat="przewod_24", r=2.0,
                  punkty=[g, (g[0] - 8, g[1], g[2]), (g[0] - 8, y_m, 30), (rx + 146, y_m, 30), (rx + 146, ry + 10, 30),
                          (rx + 140 + 2, ry + 10, 30)], od="listwa: łańcuch E-stop → S_stow",
                  do="IoT Relay wejście „+/−” (− do FAN1/GPIO17)", bom="E7", trasa="z dławnicy po posadzce do przekaźnika",
                  styk=["skrzynka_dlawnice", "przekaznik_IoT"]))
    X0 = S["x0"] + S["wym"][0]
    T.append(dict(nazwa="przewod_siec_zasilacz", rodzaj="przewod", mat="przewod_230", r=3.5,
                  punkty=[(X0, S["y0"] + 20, 40), (X0 + 60, S["y0"] + 20, 40), (X0 + 120, S["y0"] - 60, 4)],
                  od="zasilacz LRS-150-24 (przez bezpiecznik)", do="gniazdo sieciowe (z RCD)", bom="E7",
                  trasa="osobna dławnica w ściance +X", styk=["skrzynka_korpus"]))
    return T


def _bez_powtorzen(pts):
    out = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, out[-1]) > 1e-6:
            out.append(p)
    return out


NAZWA_DLAWNICY = {"przewod_silnik_Z": "silnik Z", "przewod_krancowka_Z": "krańcówka Z", "przewod_sonda": "sonda",
                  "przewod_silnik_X": "silnik X", "przewod_krancowka_X": "krańcówka X",
                  "przewod_krancowka_Y_R": "krańcówka Y R", "przewod_krancowka_Y_L": "krańcówka Y L"}


def kontrola_przewodow(det, trasy, tol=0.5):
    """Przewody a bryły części: przenikanie (objętość wspólna > tol mm³) odcinek po odcinku. Pomija części
    z t["styk"] (prefiksy: złącze na początku, dławnica / gniazdo na końcu)."""
    czesci = [(d, _bb(d.bryla)) for d in det if d.grupa != "przewody"]
    wynik = {}
    for t in trasy:
        r = t["r"]
        for a, b in zip(t["punkty"], t["punkty"][1:]):
            va, vb = cq.Vector(*a), cq.Vector(*b)
            if (vb - va).Length < 1e-6:
                continue
            cyl = cq.Solid.makeCylinder(r, (vb - va).Length, va, (vb - va).normalized())
            lo = [min(p, q) - r for p, q in zip(a, b)]
            hi = [max(p, q) + r for p, q in zip(a, b)]
            for d, B in czesci:
                if d.nazwa.startswith(tuple(t.get("styk", []))):
                    continue
                if B.xmax < lo[0] or B.xmin > hi[0] or B.ymax < lo[1] or B.ymin > hi[1] or B.zmax < lo[2] or B.zmin > hi[2]:
                    continue
                try:
                    v = cyl.intersect(d.bryla.val()).Volume()
                except Exception:
                    v = 0.0
                if v > tol:
                    k = (t["nazwa"], d.nazwa)
                    wynik[k] = wynik.get(k, 0.0) + v
    return [(a, b, round(v, 1)) for (a, b), v in wynik.items()]


def dlugosci_z_ruchem(D_ref: Detalizator, zloz, polozenia):
    """Długość każdej trasy w położeniach skrajnych (pętle zmieniają długość z ruchem) – maksimum."""
    maks = {}
    for (x, y, z) in polozenia:
        det = D_ref.detal(zloz(x, y, z, False))
        for t in trasy_przewodow(det, D_ref):
            maks[t["nazwa"]] = max(maks.get(t["nazwa"], 0.0), t["dl_mod_m"])
    return maks


def przewody_bryly(trasy):
    out = []
    for t in trasy:
        out.append(Detal(t["nazwa"], C.przewod(t["punkty"], t["r"]), "przewody", t["mat"], t["bom"],
                         f"{t['od']} → {t['do']}", {}, "przewody"))
    return out


# ------------------------------------------------------------------ kontrola montażowa (części w spoczynku względem siebie)
# Jawna lista styków zamierzonych (przegląd W2): (prefiks A, prefiks B) → (maks. zagłębienie [mm], opis).
# Zagłębienie = najmniejszy wymiar części wspólnej. Wartości > 0 to uproszczenia modeli części kupnych (bryła
# zastępcza nachodzi na sąsiednią). "@sufiks" = ta sama część co A + sufiks (np. silnik_Y_L × silnik_Y_L_pokrywy) – zmierzone na modelu 1:1 w położeniu odniesienia i 8 skrajnych; przekroczenie
# o > 0,01 mm = KOLIZJA. Pary spoza listy: objętość wspólna > 1 mm³ = KOLIZJA. Złączne zawsze sprawdzane.
STYKI_1DO1 = {
    # pary robocze i sztywno skręcone, które test ruchu w Blenderze widzi jako „ruchome” – limit 0: prześwit dozwolony,
    # każde przenikanie = KOLIZJA (ostrzej niż cad/model.py STYKI dla tych samych par)
    ("kolo_Y_*[0-9]", "szyna_Y_?"): (0.0, "kółko V toczy się w rowku szyny 2040 (styk roboczy); w modelu przy neutralnym "
                                         "mimośrodzie profil kółka jest 0,72 mm od ścian rowka – docisk ustawia tulejka "
                                         "mimośrodowa przy montażu (docs/04)"),
    ("kolo_X_*[0-9]", "tor_X_*"): (0.0, "jw. dla wózka X na torze 2080"),
    ("frezarka_RT0701C", "oslona_odciag"): (0.0, "pierścień osłony zaciśnięty na korpusie Ø65 (0,5 mm luzu na promieniu "
                                                  "w modelu kupnym); para „ruchoma” w Blenderze tylko dlatego, że osłona "
                                                  "skraca się z Z (szczotka na posadzce)"),
    ("sonda_*", "oslona_odciag"): (0.0, "wspornik sondy przykręcony do pierścienia osłony (cad/model.py STYKI sonda × "
                                        "oslona)"),
    ("frezarka_RT0701C_pokrywa", "frezarka_RT0701C"): (0.98, "pokrywa silnika frezarki na korpusie (model kupny)"),
    ("frezarka_RT0701C", "tulejka_nakretka"): (0.0, "tulejka zaciskowa w wrzecionie"),
    ("tulejka_nakretka", "frez_*"): (0.0, "chwyt frezu w tulejce"),
    ("krancowka_X_wspornik", "krancowka_X"): (0.0, "mikrołącznik na wsporniku"),
    ("krancowka_podkladka_Y_?", "krancowka_Y_?"): (0.0, "mikrołącznik na podkładce"),
    ("lozysko_KFL08_wkladka", "lozysko_KFL08"): (0.0, "wkładka łożyska w oprawie"),
    ("lozysko_KP08_*", "sruba_Y_?"): (0.0, "czop śruby w łożysku"),
    ("sruba_X", "lozysko_KFL08*"): (0.0, "czop śruby w łożysku"),
    ("sruba_X", "pierscien_ustalajacy_X"): (0.0, "pierścień na czopie"),
    ("sruba_*", "sprzeglo_*"): (0.0, "czop w sprzęgle"),
    ("sruba_Y_?", "nakretka_Y_*"): (0.0, "gwint Tr8 w bloku nakrętki (otwór Ø8 = śruba Ø8)"),
    ("sruba_X", "nakretka_X"): (0.0, "jw."),
    ("krociec_odciagu", "oslona_odciag"): (0.0, "króciec w osłonie"),
    ("silnik_*", "@_pokrywy"): (0.0, "pokrywy na korpusie silnika (ten sam silnik)"),
    ("silnik_*", "@_zlacze"): (0.50, "złącze silnika wpuszczone w pokrywę (model kupny)"),
    ("silnik_*_pokrywy", "silnik_*_walek"): (0.0, "wałek w pokrywie"),
    ("silnik_*_pokrywy", "silnik_*_zlacze"): (0.0, "złącze przy pokrywie"),
    ("frez_*", "posadzka"): (3.01, "grawer: koniec frezu pracuje do 3 mm pod powierzchnią posadzki (Z −3 okna)"),
    ("sonda_*", "posadzka"): (0.01, "dotyk stopki sondy przy sondowaniu (stopka na Z = 0; cad/model.py STYKI)"),
    ("czujnik_dlugosci_korpus", "czujnik_dlugosci_wspornik"): (1.01, "korpus osadzony w półce wspornika "
                                                                     "(zakładka obrysów 1 mm z modelu uproszczonego)"),
    ("czujnik_dlugosci_tloczek", "czujnik_dlugosci_kapturek"): (3.51, "kapturek osadzony na tłoczku"),
    ("kotwa_wkret*", "posadzka"): (7.51, "trzpień wkrętu do betonu w posadzce (otwór Ø6 – bryła posadzki jest "
                                          "pełna, wiercenia nie modelujemy)"),
    ("skrzynka_E-stop_tabliczka", "skrzynka_E-stop"): (1.50, "tabliczka pod grzybkiem E-stop"),
    ("skrzynka_E-stop", "skrzynka_pokrywa"): (2.50, "korpus E-stop w otworze Ø22 pokrywy (model: pełna pokrywa)"),
    ("skrzynka_E-stop_tabliczka", "skrzynka_pokrywa"): (0.0, "tabliczka na pokrywie"),
    ("skrzynka_SKR_Pico_elementy", "skrzynka_SKR_Pico"): (0.0, "elementy na płytce"),
    ("skrzynka_*", "skrzynka_korpus"): (0.0, "elementy przykręcone do korpusu/dna"),
    ("stol_Z_SFU1605_sruba_kulowa", "stol_Z_SFU1605"): (16.0, "śruba kulowa wewnątrz korpusu stołu (model kupny "
                                                                "bez kieszeni)"),
    ("stol_Z_SFU1605_lozyska", "stol_Z_SFU1605*"): (2.0, "łożyska w blokach stołu (model kupny)"),
    ("stol_Z_SFU1605_prowadnice", "stol_Z_SFU1605*"): (0.0, "prowadnice w blokach"),
    ("stol_Z_SFU1605_wozek", "stol_Z_SFU1605"): (0.0, "wózek na prowadnicach"),
    ("silnik_Z_walek", "stol_Z_SFU1605*"): (5.0, "wałek silnika Z w sprzęgle w bloku stołu (model kupny)"),
    ("silnik_Z_pokrywy", "stol_Z_SFU1605"): (2.0, "kołnierz silnika Z w gnieździe bloku (model kupny)"),
    ("stopka_*", "@_guma"): (0.0, "guma na stopce"),
    ("podkladka_stopka_*", "stopka_*_guma"): (3.0, "guma stopki wciśnięta w podkładkę (drewno; model: bryły sztywne – "
                                                  "jak cad/model.py STYKI podkladka × stopka)"),
    ("podkladka_stopka_*", "stopka_*"): (0.0, "stopka na podkładce (drewno)"),
    ("uchwyt_65", "uchwyt_65_dystans"): (0.0, "dystans uchwytu"),
    ("uchwyt_65_dystans", "stol_Z_SFU1605_wozek"): (0.0, "dystans na wózku Z"),
    ("frez_*", "material*"): (1.01, "frez w materiale (drewno, przejście 1 mm)"),
    ("krazek*", "material*"): (0.0, "krążek pomiarowy na materiale (drewno)"),
}
ZLACZNE = ("sruby_", "nakretki_", "tulejki_")


def styk_1do1(a, b):
    """(maks. zagłębienie, opis) dla pary z listy STYKI_1DO1 (wzorce fnmatch na całą nazwę) albo None."""
    from fnmatch import fnmatchcase
    for (x, y), v in STYKI_1DO1.items():
        for p, q in ((a, b), (b, a)):
            if fnmatchcase(p, x) and (q == p + y[1:] if y.startswith("@") else fnmatchcase(q, y)):
                return v
    return None


def _dozwolony_styk(a, b):
    """Zgodność wsteczna (eksport do Blendera): para jest na jawnej liście styków."""
    return styk_1do1(a, b) is not None


def kontrola_montazowa(det, tol=1.0, styki_out=None):
    """Przenikanie brył między częściami. Złączne (śruby, nakrętki, tulejki) sprawdzane zawsze – wspólna objętość
    > tol mm³ = śruba bez otworu albo łeb w części. Pary z STYKI_1DO1: KOLIZJA, gdy zagłębienie przekracza limit
    o > 0,01 mm. Pozostałe pary: objętość wspólna > tol mm³ = KOLIZJA. styki_out – dict na zmierzone zagłębienia."""
    wynik = []
    bb = [(d, _bb(d.bryla)) for d in det if d.grupa != "przewody"]
    for i, (a, A) in enumerate(bb):
        for (b, B) in bb[i + 1:]:
            if A.xmax < B.xmin - 0.01 or B.xmax < A.xmin - 0.01 or A.ymax < B.ymin - 0.01 or B.ymax < A.ymin - 0.01 or \
               A.zmax < B.zmin - 0.01 or B.zmax < A.zmin - 0.01:
                continue
            zl = a.nazwa.startswith(ZLACZNE) or b.nazwa.startswith(ZLACZNE)
            lim = None if zl else styk_1do1(a.nazwa, b.nazwa)
            try:
                w = a.bryla.intersect(b.bryla).val()
                v = w.Volume()
                g = min(w.BoundingBox().xlen, w.BoundingBox().ylen, w.BoundingBox().zlen) if v > 0 else 0.0
            except Exception:
                v, g = 0.0, 0.0
            if lim is not None:
                if styki_out is not None:
                    k = (a.nazwa, b.nazwa)
                    styki_out[k] = max(styki_out.get(k, 0.0), g if v > tol else 0.0)
                if v > tol and g > lim[0] + 0.01:
                    wynik.append((a.nazwa, b.nazwa, v))
            elif v > tol:
                wynik.append((a.nazwa, b.nazwa, v))
    return wynik


# ------------------------------------------------------------------ test krańcówek
def test_krancowek(pr: Projekt, nadjazd=3.0):
    """Bazowanie: w położeniu bazowania (X max, Y max, Z = Z_BAZA) rolka nie dotyka zderzaka, po `nadjazd` mm – dotyka.
    Zwraca listę dict(krancowka, os, styk_w_bazie, styk_po_nadjezdzie, zderzak)."""
    MB, M = pr.MB, pr.M
    D = Detalizator(pr)
    wyn = {}
    for d_over in (0.0, nadjazd):
        det = D.detal(M.zloz(MB.X_OKNO[1] + d_over, MB.Y_OKNO[1] + d_over, MB.Z_BAZA + d_over, False))
        po = {d.nazwa: d for d in det}
        for k in sorted(n for n in po if n.startswith("krancowka_") and "wspornik" not in n and "podkladka" not in n):
            A = _bb(po[k].bryla)
            styki = []
            for n, d in po.items():
                if n.startswith(("krancowka", "sruby_krancowka", "nakretki_krancowka")) or d.grupa == "przewody":
                    continue
                B = _bb(d.bryla)
                if A.xmax < B.xmin or B.xmax < A.xmin or A.ymax < B.ymin or B.ymax < A.ymin or A.zmax < B.zmin or \
                        B.zmax < A.zmin:
                    continue
                try:
                    v = po[k].bryla.intersect(d.bryla).val().Volume()
                except Exception:
                    v = 0.0
                if v > 0.01:
                    styki.append(n)
            wyn.setdefault(k, {})[d_over] = styki
    out = []
    for k, r in wyn.items():
        out.append(dict(krancowka=k, os=k.split("_")[1], styk_w_bazie=r[0.0], styk_po_nadjezdzie=r[nadjazd],
                        ok=(not r[0.0]) and bool(r[nadjazd])))
    return out


# ------------------------------------------------------------------ eksport
def _sztuki_razem(det):
    szt = {}
    for d in det:
        C.dodaj_sztuki(szt, d.sztuki)
    return dict(sorted(szt.items()))


def eksport_step(det, sciezka: Path):
    asm = cq.Assembly(name="grawerka_1do1")
    for i, d in enumerate(det):
        r, g, b = KOLORY[d.mat]
        a = MATERIALY[d.mat][4]
        asm.add(d.bryla, name=f"{i:03d}_{d.nazwa}", color=cq.Color(r, g, b, a))
    asm.save(str(sciezka), exportType="STEP")


def eksport_siatek(det, katalog: Path, tol=0.08, kat=0.2):
    import numpy as np
    katalog.mkdir(parents=True, exist_ok=True)
    arr, obiekty = {}, []
    for i, d in enumerate(det):
        oid = f"{i:03d}"
        v, f = d.bryla.val().tessellate(tol, kat)
        arr[f"v{oid}"] = np.array([(p.x, p.y, p.z) for p in v], dtype=np.float32)
        arr[f"f{oid}"] = np.array(f, dtype=np.int32)
        obiekty.append(dict(id=oid, nazwa=d.nazwa, grupa=d.grupa, zespol=d.zespol, mat=d.mat, bom=d.bom, opis=d.opis,
                            sztuki=d.sztuki))
    np.savez_compressed(katalog / "siatki.npz", **arr)
    man = dict(obiekty=obiekty, materialy={k: dict(opis=v[0], kolor=v[1], metal=v[2], chropowatosc=v[3], alfa=v[4])
                                            for k, v in MATERIALY.items()})
    (katalog / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return sum(len(arr[k]) for k in arr if k.startswith("f"))


E6_DL_M = 2 * 15.24          # BOM E6: 2 szpule 50 ft (po modelu 1:1; jedna = 15,24 m nie wystarcza)
ZAPAS_PRZEWODU = 1.15    # +15 % (opaski, łuki, wyprowadzenia) + 0,3 m na końcówki


def zbuduj(nazwa: str, krancowki=True, ruch=True):
    pr = Projekt(nazwa)
    M, MB = pr.M, pr.MB
    xo, yo = MB.X_OKNO, MB.Y_OKNO
    ref = (0.0, float(sum(yo) / 2), 25.0)
    D = Detalizator(pr)
    t0 = __import__("time").time()
    det = D.detal(M.zloz(*ref, False), elektronika=True)
    trasy = trasy_przewodow(det, D)
    kol = kontrola_montazowa(det)
    kp = [("odniesienie",) + k for k in kontrola_przewodow(det, trasy)] if D.prowadniki else []
    dl_ruch, kol_skr = {}, []
    if ruch:
        pol = [(x, y, z) for x in xo for y in yo for z in (-3.0, MB.Z_BAZA)]
        Dm = Detalizator(pr)
        for (x, y, z) in pol:
            dm = Dm.detal(M.zloz(x, y, z, False), elektronika=True)
            # kontrola montażowa także w narożnikach okna (położenie odniesienia jest w środku pola – nie widzi
            # np. koła Y wjeżdżającego w płytę narożną przy Y max)
            kol_skr += [((x, y, z),) + k for k in kontrola_montazowa(dm)]
            tr = trasy_przewodow(dm, Dm)
            for t in tr:
                dl_ruch[t["nazwa"]] = max(dl_ruch.get(t["nazwa"], 0.0), t["dl_mod_m"])
            if Dm.prowadniki:     # przewody a części – w każdym narożniku okna (beton z prowadnikami kablowymi)
                kp += [((x, y, z),) + k for k in kontrola_przewodow(dm, tr)]
    for t in trasy:
        t["dl_max_m"] = max(t["dl_mod_m"], dl_ruch.get(t["nazwa"], 0.0))
        t["dl_ciecia_m"] = round(t["dl_max_m"] * ZAPAS_PRZEWODU + 0.3, 2)
    kr = test_krancowek(pr) if krancowki else []
    det_p = det + przewody_bryly(trasy)
    return dict(pr=pr, D=D, det=det, det_p=det_p, trasy=trasy, kolizje=kol, kolizje_skrajne=kol_skr, krancowki=kr,
                kolizje_przewodow=kp,
                ref=ref, polozenia_skrajne=8 if ruch else 0,
                czas=__import__("time").time() - t0)


def raport(w: dict) -> dict:
    det, trasy = w["det"], w["trasy"]
    czesci = []
    for d in det:
        czesci.append(dict(nazwa=d.nazwa, zespol=d.zespol, material=MATERIALY[d.mat][0], mat=d.mat, bom=d.bom, opis=d.opis,
                           sztuki=d.sztuki))
    e6 = sum(t["dl_ciecia_m"] for t in trasy if t["bom"] == "E6")
    return dict(projekt=w["pr"].nazwa, polozenie_odniesienia=w["ref"], liczba_detali=len(det), czesci=czesci,
                zlaczne=_sztuki_razem(det), przewody=[{k: v for k, v in t.items() if k != "punkty"} for t in trasy],
                e6_potrzeba_m=round(e6, 2), e6_w_bom_m=E6_DL_M, kolizje_montazowe=[list(k) for k in w["kolizje"]],
                polozenia_skrajne=w["polozenia_skrajne"],
                kolizje_skrajne=[[list(k[0])] + list(k[1:]) for k in w["kolizje_skrajne"]],
                krancowki=w["krancowki"], uwagi=[list(u) for u in dict.fromkeys(w["D"].uwagi)],
                kolizje_przewodow=[[k[0] if isinstance(k[0], str) else list(k[0])] + list(k[1:])
                                   for k in w.get("kolizje_przewodow", [])])


def _spakuj(plik: Path):
    """STEP 1:1 ma ~17 MB – do repozytorium idzie .step.zip (~3 MB), surowy plik jest w .gitignore."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("powtarzalne", Path(__file__).with_name("powtarzalne.py"))
    pw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pw)
    pw.zip_staly(pw.ustal_step(plik), plik.with_suffix(".step.zip"))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("projekt", nargs="?", default="beton", choices=["beton", "drewno"])
    ap.add_argument("--bez-ruchu", action="store_true", help="długości przewodów tylko w położeniu odniesienia")
    ap.add_argument("--bez-step", action="store_true")
    a = ap.parse_args(argv)
    w = zbuduj(a.projekt, ruch=not a.bez_ruchu)
    root = BETON if a.projekt == "beton" else REPO / "cnc-drewno"
    out = root / "cad" / "out"
    out.mkdir(parents=True, exist_ok=True)
    r = raport(w)
    (out / "model_1do1.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    ntr = eksport_siatek(w["det_p"], out / "blender_1do1")
    if not a.bez_step:
        eksport_step(w["det_p"], out / "grawerka_1do1.step")
        _spakuj(out / "grawerka_1do1.step")
    print(f"{a.projekt}: {r['liczba_detali']} detali + {len(w['trasy'])} przewodów, {ntr} trójkątów, "
          f"{sum(r['zlaczne'].values())} szt. złącznych/kupnych drobnych, E6 potrzeba {r['e6_potrzeba_m']} m "
          f"(w BOM {E6_DL_M} m), kolizje montażowe: {len(r['kolizje_montazowe'])} (odniesienie) + "
          f"{len(r['kolizje_skrajne'])} ({r['polozenia_skrajne']} położeń skrajnych), krańcówki OK: "
          f"{sum(k['ok'] for k in r['krancowki'])}/{len(r['krancowki'])} ({w['czas']:.0f} s)")
    for k in r["kolizje_skrajne"]:
        print("  KOLIZJA w", k)
    for k in r["kolizje_przewodow"]:
        print("  PRZEWÓD PRZENIKA", k)
    bledy = len(r["kolizje_montazowe"]) + len(r["kolizje_skrajne"]) + sum(not k["ok"] for k in r["krancowki"]) + \
        len(r["kolizje_przewodow"])
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
