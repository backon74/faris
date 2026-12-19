# Faris API. Render builds this image (design contract, Section 1).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

COPY pyproject.toml ./
RUN pip install --no-cache-dir .

COPY app ./app

RUN useradd --create-home faris
USER faris

# Render sets PORT.
CMD ["sh", "-c", "uvicorn app.main:app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
