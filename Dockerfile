FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=8080

WORKDIR /app

COPY requirements.txt requirements-ocr.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# OCR is optional; the default image handles text, DOCX and text-layer PDFs.
ARG INSTALL_OCR=false
RUN if [ "$INSTALL_OCR" = "true" ]; then \
      apt-get update && apt-get install -y --no-install-recommends libgomp1 libgl1 \
      && rm -rf /var/lib/apt/lists/* \
      && pip install --no-cache-dir -r requirements-ocr.txt; \
    fi

COPY backend ./backend
COPY configs ./configs

EXPOSE 8080

CMD ["sh", "-c", "uvicorn backend.main:app --host ${APP_HOST} --port ${APP_PORT}"]
