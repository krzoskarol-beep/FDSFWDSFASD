# Grawerka do betonu – regeneracja wyników. Uruchamiać z katalogu cnc-beton/.
PY ?= python

.PHONY: wszystko obliczenia testy symulacja cad bom czysc

wszystko: obliczenia bom symulacja testy

obliczenia:
	$(PY) calc/mechanika.py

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
