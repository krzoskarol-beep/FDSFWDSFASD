# AI Quant Lab — obraz usługi (etap 8). Wyłącznie handel papierowy: obraz nie zawiera kluczy giełd
# ani żadnej ścieżki do prawdziwych zleceń. Budowanie z katalogu głównego repozytorium:
#   docker compose -f quant_lab/deploy/docker-compose.yml up -d --build
# Pełny obraz (nie -slim): zawiera libgomp1 (OpenMP dla LightGBM/XGBoost), więc budowa nie wymaga apt.
FROM python:3.13

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    QUANT_LAB_HOME=/data

RUN useradd --create-home --uid 1000 lab \
    && mkdir -p /data && chown lab:lab /data

WORKDIR /app
COPY quant_lab/requirements.txt quant_lab/requirements.txt
# Opcjonalny dodatkowy urząd certyfikacji (np. firmowe proxy TLS) jako sekret BuildKit — nie trafia do obrazu:
#   docker build --secret id=extra_ca,src=/ścieżka/ca.crt -f quant_lab/deploy/Dockerfile -t quant-lab:latest .
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r quant_lab/requirements.txt
COPY quant_lab quant_lab
RUN rm -rf quant_lab/store quant_lab/tests/__pycache__

USER lab
VOLUME ["/data"]
HEALTHCHECK --interval=5m --timeout=60s --start-period=2h --retries=3 \
    CMD ["python", "-m", "quant_lab", "healthcheck"]
CMD ["python", "-m", "quant_lab", "service"]
