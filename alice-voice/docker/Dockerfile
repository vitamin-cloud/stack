FROM python:3.11-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg libsndfile1 build-essential \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Fallback copy of the code. The live code is the stack folder mounted at
# /stack (updated by `av update`), which takes priority via PYTHONPATH.
COPY alicevoice/ alicevoice/
COPY requirements.txt docker/Dockerfile /app/baked/
RUN printf '#!/bin/sh\nexec python -P -m alicevoice "$@"\n' > /usr/local/bin/av \
 && chmod +x /usr/local/bin/av

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/stack:/app
