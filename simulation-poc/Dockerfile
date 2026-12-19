FROM python:3.12-slim

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md constraints.txt ./
COPY src ./src

RUN python -m pip install --no-cache-dir -r constraints.txt && python -m pip install --no-cache-dir --no-deps .

USER 10001:10001

ENTRYPOINT ["python", "-m", "pentagon_simulation_poc"]
