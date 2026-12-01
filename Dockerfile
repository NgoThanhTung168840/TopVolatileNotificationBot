FROM python:3.12.8-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /opt/volatile-notifier

RUN addgroup --system --gid 10001 app \
    && adduser --system --uid 10001 --ingroup app --home /nonexistent --no-create-home app

COPY requirements.lock ./

RUN python -m pip install --no-cache-dir --requirement requirements.lock

COPY --chown=app:app app ./app

USER 10001:10001

ENTRYPOINT ["python", "-m", "app.main"]
