# L'application Convention Claire (interface Gradio) dans une boîte Docker.
# Elle a besoin, à côté : de la base PostgreSQL (service « base »), d'Ollama pour
# transformer la question en vecteur (bge-m3) et d'un modèle (Groq ou Ollama).
# Aucun secret n'est copié dans l'image : tout arrive par des variables d'environnement.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GRADIO_SERVER_NAME=0.0.0.0 \
    GRADIO_SERVER_PORT=7860 \
    GRADIO_ANALYTICS_ENABLED=False

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/

# Utilisateur sans droits d'administrateur (numéro 1000, demandé par certains hébergeurs)
RUN useradd --create-home --uid 1000 appli
USER appli

EXPOSE 7860
CMD ["python", "src/interface.py"]
