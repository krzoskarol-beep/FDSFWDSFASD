"""Konfiguracja maszyny i progów dla modułu autolevel."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Konfiguracja:
    # przesunięcie sondy względem osi frezu (pozycja sondy = narzędzie + offset)
    sonda_dx: float = 60.0
    sonda_dy: float = 0.0
    sonda_dz_nom: float = -15.0        # stopka poniżej końca frezu (tylko do kontroli kalibracji)
    sonda_dz_tolerancja: float = 5.0   # kalibracja musi dać dz_nom +- tyle
    # zakres ruchu NARZĘDZIA we współrzędnych roboczych G54 (po bazowaniu)
    x_min: float = -70.0
    x_max: float = 410.0
    y_min: float = -10.0
    y_max: float = 610.0
    z_max: float = 60.0                # najwyżej, gdzie wolno kazać jechać osi Z (G54)
    # sondowanie
    z_przejazd_sondy: float = 20.0     # Z narzędzia przy przejazdach sondy (G54)
    zakres_szukania: float = 14.0      # < min(|dz|, nadskok) - 1: zacięta sonda nie wbije frezu
    posuw_szybki: float = 150.0        # mm/min, pierwszy dotyk
    posuw_wolny: float = 25.0          # mm/min, pomiar
    odskok: float = 1.0                # mm po pierwszym dotyku
    # walidacja mapy
    tol_powtarzalnosc: float = 0.05    # mm, ponowny pomiar pierwszego punktu
    tol_odstajacy: float = 0.60        # mm, odchyłka punktu od płaszczyzny sąsiadów
    max_nachylenie: float = 0.05       # 5 % między sąsiednimi punktami
    max_zakres: float = 12.0           # mm, max - min mapy
    tol_interpolacja: float = 0.15     # mm, próg propozycji zagęszczenia
    tol_weryfikacja: float = 0.10      # mm, punkty kontrolne po przestawieniu ramy
    max_wiek_weryfikacji_min: float = 60.0  # min; starszy wynik weryfikacji nie dopuszcza korekty (0 = bez limitu)
    tol_pozycja_prb: float = 0.05      # mm, zgodność XY raportu PRB z oczekiwaną
    # korekcja ścieżki
    dlugosc_segmentu: float = 3.0      # mm, podział linii do interpolacji
    tolerancja_luku: float = 0.01      # mm, cięciwa przy linearyzacji G2/G3
    min_wysokosc_przejazdu: float = 2.0  # mm nad powierzchnią: G0 w XY poniżej = błąd
    posuw_blokady: float = 200.0       # mm/min dla G38.5 (test „sonda schowana”)
    rozkrecenie_s: float = 3.0         # s pauzy po M3 (Makita nie ma sterowania obrotami)
    extra: dict = field(default_factory=dict)
    z_min: float = -3.0  # dolna pozycja modelu CAD betonu, do weryfikacji w G54
    max_glebokosc: float = 2.0  # mm względem powierzchni, niezależnie od limitów G54

    @classmethod
    def wczytaj(cls, sciezka: str | Path | None) -> "Konfiguracja":
        if sciezka is None:
            return cls()
        dane = json.loads(Path(sciezka).read_text(encoding="utf-8"))
        znane = {k: v for k, v in dane.items() if k in cls.__dataclass_fields__}
        return cls(**znane)

    def zapisz(self, sciezka: str | Path) -> None:
        Path(sciezka).write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False),
                                 encoding="utf-8")

    def osiagalny_dla_narzedzia(self, x: float, y: float, eps: float = 1e-6) -> bool:
        return (self.x_min - eps <= x <= self.x_max + eps
                and self.y_min - eps <= y <= self.y_max + eps)

    def osiagalny_dla_sondy(self, x: float, y: float) -> bool:
        """Czy sonda może stanąć nad punktem (x, y) – narzędzie jedzie do (x-dx, y-dy)."""
        return self.osiagalny_dla_narzedzia(x - self.sonda_dx, y - self.sonda_dy)

    def obszar_mierzalny(self) -> tuple[float, float, float, float]:
        """Prostokąt, który sonda realnie może zmierzyć (xmin, xmax, ymin, ymax)."""
        return (self.x_min + self.sonda_dx, self.x_max + self.sonda_dx,
                self.y_min + self.sonda_dy, self.y_max + self.sonda_dy)
