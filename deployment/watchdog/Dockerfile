FROM python:3.13-slim-bookworm

ENV PYTHONUNBUFFERED=1

RUN groupadd -g 1001 app && useradd -u 1001 -g app -d /app -s /bin/false app

COPY --chown=1001:1001 watchdog.py /app/watchdog.py

WORKDIR /app
USER app

CMD ["python", "watchdog.py"]
