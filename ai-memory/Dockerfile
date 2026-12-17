# RiskFix AI & Memory service
# Works as-is on Render, Railway and any host that injects $PORT.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

# Dependencies first so a code change does not reinstall them.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# No keys are baked in. GEMINI_API_KEY and HINDSIGHT_API_KEY must be set as
# environment variables by the host, never committed to the image.
EXPOSE 8000

# Shell form on purpose: $PORT has to be expanded at runtime.
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
