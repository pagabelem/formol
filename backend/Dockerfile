FROM python:3.11-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libpq5 && rm -rf /var/lib/apt/lists/*
COPY certs/mkcert-rootCA.crt /usr/local/share/ca-certificates/mkcert-rootCA.crt
RUN update-ca-certificates
COPY requirements.txt .
# torch CPU uniquement : image plus légère
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu torch==2.5.1 && pip install -r requirements.txt
# Modèles préchargés dans l'image (pas de téléchargement à l'exécution)
RUN python -m spacy download fr_core_news_md || true
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('paraphrase-multilingual-MiniLM-L12-v2')" || true
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
