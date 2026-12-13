"""Stopki kotwiące (opcja, P.STOPKI_KOTWIACE): czy 4 kątowniki z wkrętami do betonu trzymają ramę w 0,05 mm.

Uruchomienie:  python calc/kotwienie.py   (z katalogu cnc-beton)
Wynik:         tabela w docs/15_mocowanie_poslizg.md między znacznikami <!-- kotwienie:… --> (nadpisywana)

Siła obliczeniowa: szczyt S4 z symulacji nadzoru (ziarno granitu, docs/11) – największa siła pozioma w
projekcie, większa od siły poślizgu ramy na gumie. Model zachowawczy: całą siłę biorą kątowniki (tarcie stopek
pominięte). Wartości, których nie zmierzono (tarcie stal–Al anodowane, zależność moment → docisk), są w raporcie
oznaczone NIEZWERYFIKOWANE i mają próbę na miejscu (docs/15 rozdz. 6).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import parametry as P  # noqa: E402
import geometria as GE  # noqa: E402

DOC = ROOT / "docs" / "15_mocowanie_poslizg.md"
ZN_START, ZN_KONIEC = "<!-- kotwienie:start (calc/kotwienie.py) -->", "<!-- kotwienie:koniec -->"

F_S4 = 134.6              # N – szczyt S4 (docs/11, tabela scenariuszy); test pilnuje zgodności z docs/11
N_KAT = 4                 # kątowniki
N_M5 = 2 * N_KAT          # śruby M5 do poprzeczek
KRYTERIUM = 0.05          # mm – próg poślizgu nadzoru sekcji (docs/15 rozdz. 5)
MI_STAL_AL = 0.2          # stal malowana / Al anodowane, sucho – wartość projektowa, NIEZWERYFIKOWANE
MI_STAL_BETON = 0.3       # stal malowana / beton zapylony – wartość projektowa, NIEZWERYFIKOWANE
M5_MOMENT = 3.0           # N·m – dokręcenie M5 w nakrętce T przyjęte w projekcie (docs/15 rozdz. 6), bez dynamometru
K_TARCIA_GWINTU = 0.2     # współczynnik momentu T = K·F·d (sucho, stal) – NIEZWERYFIKOWANE
ALFA_AL, ALFA_BETON = 23e-6, 12e-6    # 1/K
DT_PRACA = 10.0           # K – zmiana temperatury hali od zakotwienia, dla której liczymy siły
KOLNIERZ_R = 8.5          # mm – promień kołnierza wkrętu (Ø17, przybliżenie modelu 1:1)
T_US = 3 / 16 * 25.4      # mm – grubość kątownika R11 w BOM USA (2,5"×2,5"×3/16")


def przekroj(t=None):
    """Moment bezwładności półki kątownika przy zginaniu poza jej płaszczyzną (szerokość = długość odcinka)."""
    t = GE.KOTWA_T if t is None else t
    return P.KOTWA_L * t ** 3 / 12.0


def podatnosc(t=None):
    """Przemieszczenie na 1 N siły poziomej prostopadłej do poprzeczki (Y) w osi M5 [mm/N].

    ramie: półka pionowa jako wspornik utwierdzony w narożu, siła w osi M5 (h = KOTWA_RAMIE): h³/(3EI);
    z_polka: + obrót naroża, bo półka pozioma ugina się między narożem a krawędzią kołnierza wkrętu
    (a = oś wkrętu − naroże − promień kołnierza): h²·a/(EI) – górna granica (naroże nieoparte o posadzkę)."""
    EI = P.E_STAL * przekroj(t)
    h = GE.KOTWA_RAMIE
    a = (GE.KOTWA_OTW_Y - GE.KOTWA_Y0) - KOLNIERZ_R
    ramie = h ** 3 / (3 * EI)
    return {"ramie": ramie, "z_polka": ramie + h ** 2 * a / EI, "h": h, "a": a, "I": przekroj(t)}


def docisk_m5(moment=M5_MOMENT, d=5.0):
    """Siła docisku śruby z momentu: F = T / (K·d) [N] – zależność NIEZWERYFIKOWANE (K 0,15–0,3)."""
    return moment * 1000.0 / (K_TARCIA_GWINTU * d)


def bilans(F=F_S4):
    """Zapasy i przemieszczenia przy sile F [N] na całą ramę."""
    pod = podatnosc()
    pod_us = podatnosc(T_US)
    f1 = F / N_KAT
    # kierunek Y: półki pionowe zginane (wszystkie 4 kątowniki – śruby trzymają w obie strony)
    dY = f1 * pod["ramie"]
    dY_max = f1 * pod["z_polka"]
    # kierunek X: wzdłuż rowka poprzeczki nakrętka T trzyma tylko tarciem (otwór Ø5,5 na M5 – luz 0,5 mm)
    N_m5_wym = F / (MI_STAL_AL * N_M5)
    N_m5 = docisk_m5()
    # półka pozioma na posadzce: otwór Ø8,5 na wkręt Ø7,5 (luz 1 mm) – też tylko tarcie pod kołnierzem
    N_wkr_wym = F / (MI_STAL_BETON * N_KAT)
    # temperatura: rama Al rośnie względem posadzki; w Y przejmują to zginane półki pionowe (para przód–tył)
    rozst_y = 2 * GE.KOTWA_OTW_Y
    rozst_x = 2 * P.KOTWA_X
    dl_y = (ALFA_AL - ALFA_BETON) * rozst_y * DT_PRACA
    F_term_y = (dl_y / 2) / pod["ramie"]                  # górna granica (sztywniejszy model)
    dl_x = (ALFA_AL - ALFA_BETON) * rozst_x * DT_PRACA
    F_term_x = P.E_AL * (ALFA_AL - ALFA_BETON) * DT_PRACA * P.P2040_A   # pełne zablokowanie poprzeczki
    tarcie_kat = 2 * MI_STAL_AL * N_m5                     # nośność tarciowa jednego kątownika wzdłuż X
    dt_poslizg_x = tarcie_kat / (P.E_AL * (ALFA_AL - ALFA_BETON) * P.P2040_A)
    masa = 7.85e-6 * (2 * GE.KOTWA_A - GE.KOTWA_T) * GE.KOTWA_T * P.KOTWA_L
    return {
        "F": F, "F_kat": f1, "I": pod["I"], "h": pod["h"], "a": pod["a"],
        "dY": dY, "dY_max": dY_max, "dY_us": f1 * pod_us["ramie"], "dY_max_us": f1 * pod_us["z_polka"],
        "sztywnosc_us": pod["ramie"] / pod_us["ramie"],
        "N_m5_wym": N_m5_wym, "N_m5": N_m5, "zapas_m5": N_m5 / N_m5_wym,
        "N_wkr_wym": N_wkr_wym,
        "dl_y": dl_y, "F_term_y": F_term_y, "dl_x": dl_x, "F_term_x": F_term_x, "tarcie_kat": tarcie_kat,
        "dt_poslizg_x": dt_poslizg_x,
        "masa_kat": masa, "masa": N_KAT * masa,
        "regulacja": (P.H_STOPA - P.KOTWA_FASOLKA, P.H_STOPA + P.KOTWA_FASOLKA),
    }


def f(x, n=1):
    x = round(x, n) + 0.0
    return f"{x:.{n}f}".replace(".", ",")


def raport(b=None) -> str:
    b = bilans() if b is None else b
    d, L, gl, mom = P.KOTWA_WKRET
    ok = "OK" if b["dY_max"] <= KRYTERIUM else "PRZEKROCZONE"
    T = [ZN_START,
         "",
         f"Siła obliczeniowa **{f(b['F'])} N** (szczyt S4, ziarno granitu – docs/11), cała na {N_KAT} kątownikach "
         f"(tarcie stopek pominięte): {f(b['F_kat'], 2)} N na kątownik. Kątownik {f(GE.KOTWA_A, 0)}×"
         f"{f(GE.KOTWA_A, 0)}×{f(GE.KOTWA_T, 0)} S235, odcinek {f(P.KOTWA_L, 0)} mm, I = {f(b['I'], 0)} mm⁴.",
         "",
         "| sprawdzenie | wynik | warunek | uwagi |",
         "|---|---:|---|---|",
         f"| ugięcie półki pionowej w Y (wspornik, ramię {f(b['h'])} mm) | {f(b['dY'] * 1000, 1)} µm | ≤ "
         f"{f(KRYTERIUM * 1000, 0)} µm – {ok} | E stali {f(P.E_STAL / 1000, 0)} GPa |",
         f"| jw. + obrót naroża (półka pozioma do kołnierza wkrętu, a = {f(b['a'])} mm) – górna granica | "
         f"{f(b['dY_max'] * 1000, 1)} µm | ≤ {f(KRYTERIUM * 1000, 0)} µm – {ok} | naroże nieoparte o posadzkę |",
         f"| jw. dla kątownika z BOM USA 2,5\"×3/16\" (t = {f(T_US, 2)} mm) | {f(b['dY_max_us'] * 1000, 1)} µm | ≤ "
         f"{f(KRYTERIUM * 1000, 0)} µm – {'OK' if b['dY_max_us'] <= KRYTERIUM else 'PRZEKROCZONE'} | "
         f"sztywność ×{f(b['sztywnosc_us'], 2)} |",
         f"| docisk M5 potrzebny w X (tarcie stal–Al μ {f(MI_STAL_AL)}, {N_M5} śrub) | {f(b['N_m5_wym'], 0)} N "
         f"na śrubę | ≤ docisk z {f(M5_MOMENT, 0)} N·m ≈ {f(b['N_m5'], 0)} N (×{f(b['zapas_m5'], 0)}) | wzdłuż rowka "
         "nakrętka T trzyma tylko tarciem; μ i K = 0,2 NIEZWERYFIKOWANE |",
         f"| docisk wkrętu do betonu potrzebny (μ stal–beton {f(MI_STAL_BETON)}, {N_KAT} wkręty) | "
         f"{f(b['N_wkr_wym'], 0)} N na wkręt | docisk z {f(mom, 0)} N·m – NIEZWERYFIKOWANE | otwór Ø"
         f"{f(P.KOTWA_OTW_D)} na Ø{f(d)}: luz 1 mm, bez docisku rama przesunie się o luz; próba rozdz. 6 |",
         f"| rozszerzalność Al–beton w Y przy ΔT {f(DT_PRACA, 0)} K (rozstaw wkrętów {f(2 * GE.KOTWA_OTW_Y, 0)} mm) | "
         f"{f(b['dl_y'] * 1000, 0)} µm, siła ≤ {f(b['F_term_y'], 0)} N na kątownik | przejmują zginane półki | "
         "siła wewnętrzna – rama nie przesuwa się względem wzorca S7 |",
         f"| rozszerzalność w X (kątowniki tej samej poprzeczki, rozstaw {f(2 * P.KOTWA_X, 0)} mm) | "
         f"{f(b['dl_x'] * 1000, 0)} µm; pełne zablokowanie ≈ {f(b['F_term_x'], 0)} N | nośność tarcia jednego "
         f"kątownika ≈ {f(b['tarcie_kat'], 0)} N → złącze M5 przesuwa się od ΔT ≈ {f(b['dt_poslizg_x'])} K | "
         f"przesuw symetryczny, ≤ {f(b['dl_x'] / 2 * 1000, 0)} µm na stronę; przy ΔT > {f(DT_PRACA, 0)} K "
         "poluzować i dokręcić M5, nowy pomiar bazowy S7 (rozdz. 6) |",
         f"| masa kątowników (bez wkrętów) | {f(b['masa'], 2)} kg | – | {f(b['masa_kat'], 2)} kg/szt.; poza masą "
         "maszyny, montowane tylko przy kotwieniu |",
         f"| wysokość ramy, przy której kątownik sięga posadzki | H_STOPA {f(b['regulacja'][0], 0)}–"
         f"{f(b['regulacja'][1], 0)} mm | projekt {f(P.H_STOPA, 0)} mm | otwory podłużne ±{f(P.KOTWA_FASOLKA, 0)} mm |",
         "",
         f"Wkręt do betonu {f(d)}×{f(L, 0)}: wiertło Ø6, głębokość otworu ≥ {f(gl, 0)} mm, moment {f(mom, 0)} N·m, "
         f"posadzka ≥ {f(P.KOTWA_BETON_MIN, 0)} mm, od krawędzi płyty, rysy i dylatacji ≥ "
         f"{f(P.KOTWA_KRAWEDZ_MIN, 0)} mm (karta producenta). Nośność w konkretnej posadzce – NIEZWERYFIKOWANE, "
         "dlatego próba ciągnięcia jest warunkiem pracy.",
         "",
         ZN_KONIEC]
    return "\n".join(T)


def wstaw(tekst: str, blok: str) -> str:
    i, j = tekst.index(ZN_START), tekst.index(ZN_KONIEC) + len(ZN_KONIEC)
    return tekst[:i] + blok + tekst[j:]


if __name__ == "__main__":
    b = bilans()
    DOC.write_text(wstaw(DOC.read_text(encoding="utf-8"), raport(b)), encoding="utf-8")
    print(f"ugięcie Y {b['dY'] * 1000:.1f}–{b['dY_max'] * 1000:.1f} µm, docisk M5 ×{b['zapas_m5']:.0f}; "
          f"zapisano {DOC.relative_to(ROOT)}")
