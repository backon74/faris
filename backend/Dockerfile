# Faris API. Render builds this image (design contract, Section 1).
# Build from the repository root: docker build -f backend/Dockerfile .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

COPY backend/pyproject.toml ./
RUN pip install --no-cache-dir .

COPY backend/app ./app
COPY backend/scripts ./scripts
COPY data/glossary.csv ./data/glossary.csv
COPY data/catalog ./data/catalog
COPY data/sources/sources.csv data/sources/cuts.csv ./data/sources/

RUN useradd --create-home faris
USER faris

# Render sets PORT.
CMD ["sh", "-c", "uvicorn app.main:app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
