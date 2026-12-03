FROM python:3.12-slim
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app . .
USER app
CMD ["sh", "-c", "for s in semis metals; do SUBJECT=$s python app/extract.py && SUBJECT=$s python app/verify.py && SUBJECT=$s python app/load.py || exit 1; done"]