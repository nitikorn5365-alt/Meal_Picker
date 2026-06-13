FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN addgroup --system mealpicker \
    && adduser --system --ingroup mealpicker --home /app mealpicker

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY --chown=mealpicker:mealpicker . .
RUN mkdir -p /app/data && chown mealpicker:mealpicker /app/data

USER mealpicker

EXPOSE 10000

CMD ["python", "bot.py"]
