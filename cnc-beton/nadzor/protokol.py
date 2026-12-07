"""Protokół grblHAL: komendy czasu rzeczywistego, raport stanu, odpowiedzi.

Źródło: grblHAL core – _autodocs/endpoints.md (Real-Time Commands), wiki „Report extensions”
(Realtime report), stream.h (RX_BUFFER_SIZE 1024). Sprawdzone 2026-12-04.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# komendy czasu rzeczywistego (jeden bajt, poza buforem linii)
RT_STATUS = b"?"
RT_CYKL_START = b"~"
RT_WSTRZYMAJ = b"!"
RT_RESET = b"\x18"
RT_POSUW_100 = b"\x90"
RT_POSUW_PLUS_10 = b"\x91"
RT_POSUW_MINUS_10 = b"\x92"
RT_POSUW_PLUS_1 = b"\x93"
RT_POSUW_MINUS_1 = b"\x94"
RT_JOG_ANULUJ = b"\x85"

RX_BUFOR_GRBLHAL = 1024      # domyślne RX_BUFFER_SIZE; dla starego Grbl 128 – bezpieczna wartość to mniejsza z nich
DLUGOSC_LINII_MAX = 256      # LINE_BUFFER_SIZE 257 z terminatorem

ALARMY = {
    1: "twarda krańcówka", 2: "ruch poza obszarem (soft limit)", 3: "reset w ruchu – pozycja utracona",
    4: "sonda nie w stanie początkowym (G38.5/G38.2)", 5: "sonda nie dotknęła w zakresie",
    6: "bazowanie przerwane", 8: "bazowanie: krańcówka nie zwolniona", 9: "bazowanie: krańcówka nie znaleziona",
    10: "E-stop",
}


@dataclass
class Stan:
    stan: str
    podstan: str | None = None
    mpos: tuple | None = None
    wpos: tuple | None = None
    wco: tuple | None = None
    posuw: float | None = None
    obroty: float | None = None
    pn: str = ""
    ov: tuple | None = None          # (posuw %, szybki %, wrzeciono %)
    bf: tuple | None = None          # (wolne bloki, wolne znaki RX)
    ln: int | None = None
    inne: dict = field(default_factory=dict)

    def pozycja_robocza(self, wco_ostatnie=None):
        """WPos: z raportu albo MPos − WCO (WCO grblHAL wysyła co kilka raportów)."""
        if self.wpos is not None:
            return self.wpos
        wco = self.wco or wco_ostatnie or (0.0,) * len(self.mpos)
        return tuple(m - w for m, w in zip(self.mpos, wco))


def _liczby(s):
    return tuple(float(x) for x in s.split(","))


def parsuj_status(linia: str) -> Stan | None:
    """`<Run|MPos:1.000,2.000,-0.500|FS:1500,24000|Pn:P|Ov:100,100,100>` -> Stan. Nieznane pola -> inne."""
    linia = linia.strip()
    if not (linia.startswith("<") and linia.endswith(">")):
        return None
    pola = linia[1:-1].split("|")
    nazwa, _, pod = pola[0].partition(":")
    st = Stan(stan=nazwa, podstan=pod or None)
    for p in pola[1:]:
        k, _, v = p.partition(":")
        try:
            if k == "MPos":
                st.mpos = _liczby(v)
            elif k == "WPos":
                st.wpos = _liczby(v)
            elif k == "WCO":
                st.wco = _liczby(v)
            elif k in ("FS", "F"):
                n = _liczby(v)
                st.posuw = n[0]
                st.obroty = n[1] if len(n) > 1 else None
            elif k == "Pn":
                st.pn = v
            elif k == "Ov":
                st.ov = _liczby(v)
            elif k == "Bf":
                st.bf = tuple(int(x) for x in v.split(","))
            elif k == "Ln":
                st.ln = int(v)
            else:
                st.inne[k] = v
        except ValueError:
            st.inne[k] = v
    return st


_RE_PRB = re.compile(r"^\[PRB:([-\d.,]+):([01])\]$")


def parsuj_odpowiedz(linia: str):
    """Zwraca (rodzaj, wartość): ok / error(n) / alarm(n) / status(Stan) / sonda((xyz), ok) / komunikat / inna."""
    s = linia.strip()
    if not s:
        return ("pusta", None)
    if s == "ok":
        return ("ok", None)
    if s.startswith("error:"):
        return ("error", int(s[6:]) if s[6:].isdigit() else s[6:])
    if s.startswith("ALARM:"):
        return ("alarm", int(s[6:]) if s[6:].isdigit() else s[6:])
    if s.startswith("<"):
        return ("status", parsuj_status(s))
    m = _RE_PRB.match(s)
    if m:
        return ("sonda", (_liczby(m.group(1)), m.group(2) == "1"))
    if s.startswith("["):
        return ("komunikat", s)
    return ("inna", s)


def oczysc_linie(linia: str) -> str:
    """Usuwa komentarze ( ) i ;, spacje; wielkie litery. Pusta -> ''."""
    linia = re.sub(r"\(.*?\)", "", linia.split(";")[0])
    linia = "".join(linia.split()).upper()
    if len(linia) > DLUGOSC_LINII_MAX:
        raise ValueError(f"linia dłuższa niż {DLUGOSC_LINII_MAX} znaków")
    return linia
