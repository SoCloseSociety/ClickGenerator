# Image officielle Playwright (Python + navigateurs + deps systeme preinstalles).
FROM mcr.microsoft.com/playwright/python:v1.49.1-jammy

WORKDIR /app

# Dependances Python (cache la couche tant que requirements ne change pas).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Les navigateurs sont deja dans l'image ; on s'assure de chromium.
RUN python -m playwright install chromium

COPY app ./app

ENV HEADLESS=true \
    LOG_LEVEL=INFO \
    PORT=8000

EXPOSE 8000

# Prod : plusieurs workers possibles ; le scheduler tourne dans le process.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
