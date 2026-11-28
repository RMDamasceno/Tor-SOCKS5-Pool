FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY dispatcher/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && python -c "from stem.control import Controller, EventType; assert EventType.STREAM and EventType.CIRC" \
    && useradd --system --uid 10001 --create-home app

COPY dispatcher /app/dispatcher
COPY config/settings.yaml /app/config/settings.yaml
COPY tests /app/tests
RUN chown -R app:app /app

USER app
EXPOSE 9050 8080
CMD ["python", "-m", "dispatcher.main"]
