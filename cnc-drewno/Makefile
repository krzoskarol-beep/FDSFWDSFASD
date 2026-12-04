# Grawerka do drewna – regeneracja wyników. Uruchamiać z katalogu cnc-drewno/.
# Wersja do betonu (../cnc-beton) jest importowana, nie kopiowana – musi leżeć obok.
PY ?= python

.PHONY: wszystko obliczenia testy symulacja cad bom czysc

wszystko: obliczenia bom symulacja testy

obliczenia:
	$(PY) calc/mechanika_drewno.py

bom:
	$(PY) bom/bom.py

symulacja:
	$(PY) scripts/sim_drewno.py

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
