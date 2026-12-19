FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY assess ./assess
COPY web ./web

# Railway sets PORT. The app needs no secrets: it runs shipped agents only, offline, on synthetic data.
CMD ["sh", "-c", "uvicorn assess.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
