# Image de l'interface web du journal.
#   docker build -t bujo .
#   docker run -p 8000:8000 -v bujo-data:/data bujo
FROM python:3.12-slim

# Pas de fichiers .pyc, sortie affichée immédiatement dans « docker logs ».
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Les dépendances sont installées avant de copier le code : tant que
# requirements.txt ne change pas, Docker réutilise cette étape en cache.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pyproject.toml README.md ./
COPY bujo ./bujo
RUN pip install --no-cache-dir --no-deps .

# Le serveur ne tourne pas en root. /data contient le journal et les logs ;
# c'est un volume, donc les données survivent à la suppression du conteneur.
RUN useradd --create-home bujo \
    && mkdir /data \
    && chown bujo:bujo /data
USER bujo
VOLUME ["/data"]

ENV BUJO_DATA=/data/journal.json \
    BUJO_LOG_DIR=/data/logs \
    BUJO_HOST=0.0.0.0 \
    BUJO_PORT=8000

EXPOSE 8000
CMD ["bujo-web"]
