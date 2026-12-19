FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN addgroup --system pentagon && adduser --system --ingroup pentagon pentagon

COPY pyproject.toml README.md constraints.txt ./
COPY pentagon ./pentagon
COPY apps ./apps
COPY migrations ./migrations
COPY scripts ./scripts
COPY alembic.ini ./

# Install pinned third-party dependencies first, then install the project
# without re-resolving dependency versions.
RUN pip install --no-cache-dir -r constraints.txt && pip install --no-cache-dir --no-deps .

USER pentagon

EXPOSE 8000

CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
