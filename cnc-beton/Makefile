# Grawerka do betonu – regeneracja wyników. Uruchamiać z katalogu cnc-beton/.
PY ?= python

.PHONY: wszystko obliczenia weryfikacja nadzor testy symulacja cad bom czysc

wszystko: obliczenia weryfikacja bom symulacja nadzor testy

obliczenia:
	$(PY) calc/mechanika.py

# docs/09 – niezależna weryfikacja (pełny łańcuch, bryły sztywne, MES, Monte Carlo, ulepszenia)
weryfikacja:
	$(PY) calc/weryfikacja.py

# docs/11 – nadzór pracy grblHAL na wirtualnym sterowniku (docs/10)
nadzor:
	$(PY) -m nadzor raport

bom:
	$(PY) bom/bom.py

symulacja:
	$(PY) scripts/sim_raport.py

testy:
	$(PY) -m pytest -q tests

# wymaga cadquery (pip install cadquery)
cad:
	$(PY) cad/model.py
	$(PY) cad/plaskie.py
	$(PY) cad/podglad.py

czysc:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache
