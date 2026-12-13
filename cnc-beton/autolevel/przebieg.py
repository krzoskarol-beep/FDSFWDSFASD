"""Pełny przebieg na symulatorze (używany przez testy i scripts/sim_raport.py):
skan -> mapa -> kalibracja frezu -> weryfikacja -> korekta -> grawer."""
from . import sim as S, toolcal, verify
from .correct import koryguj
from .probe_log import mapa_z_logu, punkty_z_logu
from .probe_program import program_punktow, program_sondy, siatka_dla_obszaru

GLEBOKOSC = 0.8


def skanuj(pw, cfg, x0=0, x1=400, y0=0, y1=600, krok=100, maszyna=None, **kw):
    m = siatka_dla_obszaru(x0, x1, y0, y1, krok, cfg)
    sm = maszyna or S.SimMaszyna(pw, **kw)
    rozloz(sm)
    sm.log.clear()
    sm.raport_hash()
    sm.wykonaj(program_sondy(m, cfg))
    return mapa_z_logu(sm.tekst_logu(), m, cfg), sm


def rozloz(sm):
    """Procedura: przed rozłożeniem sondy podnieś Z (inaczej ramię uderzy w beton)."""
    if not sm.sonda_rozlozona:
        sm.wykonaj(["G90 G0 Z40"])
    sm.sonda_rozlozona = True


def sonduj_punkty(sm, punkty, cfg):
    rozloz(sm)
    sm.log.clear()
    sm.raport_hash()
    sm.wykonaj(program_punktow(punkty, cfg, "test"))
    zs, _ = punkty_z_logu(sm.tekst_logu(), punkty, cfg)
    return zs


def kalibruj(m, pw, cfg, punkty=((200, 300), (190, 290), (210, 310)), f=0.10, blad_odczytu=0.0):
    return toolcal.kalibruj(m, [(x, y, pw.z(x, y) + f + blad_odczytu) for x, y in punkty], f, cfg)


def weryfikuj(m, sm, cfg):
    prog, pkt = verify.program_weryfikacji(m, cfg)
    rozloz(sm)
    sm.log.clear()
    sm.raport_hash()
    sm.wykonaj(prog)
    wynik = verify.sprawdz_log(m, sm.tekst_logu(), cfg)
    sm.sonda_rozlozona = False
    return wynik


def graweruj(m, oz, sm, cfg, zadanie=None):
    zadanie = zadanie or S.zadanie_tekstowe(glebokosc=GLEBOKOSC)
    wy, raport = koryguj(zadanie, m, oz, cfg)
    sm.sonda_rozlozona = False
    sm.log.clear()
    sm.ciecia.clear()
    sm.wykonaj(wy)
    h = lambda x, y: m.z_interp(x, y) - oz  # noqa: E731
    g = [d for (_, _, d) in S.glebokosci(sm, h, GLEBOKOSC)]
    return wy, raport, g
