FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FRIES_BIND=0.0.0.0 \
    FRIES_CLOUD_DATA=/srv/guests FRIES_THREADS=2 PORT=7860
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 fries && mkdir -p /srv/guests && chown fries:fries /srv/guests
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY setup_models.py .
COPY models/ models/
RUN python setup_models.py
COPY cloud.py feedback.py storage.py actions.py vision.py export_training.py ./
COPY dist-cloud/ dist-cloud/
USER fries
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=6s --start-period=25s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/api/health',timeout=4).close()"
CMD ["python","cloud.py"]
