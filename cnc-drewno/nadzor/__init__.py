"""Nadzór pracy grblHAL – wariant do drewna (docs/11).

Moduły wspólne (protokol, strumien, wirtualny, nadzorca, analiza) leżą w ../cnc-beton/nadzor –
jak reszta kodu wersji do betonu są importowane, nie kopiowane. Tu: scenariusze i CLI drewna.
"""
from pathlib import Path as _P

__path__.append(str(_P(__file__).resolve().parents[2] / "cnc-beton" / "nadzor"))
