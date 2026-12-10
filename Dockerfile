# Backend: FastAPI + retrieval + NLI verification (CPU only).
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/home/app/.cache/huggingface

WORKDIR /app

# CPU build of PyTorch first. Without this, sentence-transformers pulls
# the default build with the CUDA libraries, several GB that are never
# used here.
RUN pip install --upgrade pip \
    && pip install torch==2.14.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app ./app
COPY edge ./edge

# Run as a normal user. The folders below are the ones the app writes
# to; docker-compose mounts a volume on each so they survive restarts.
RUN useradd --create-home app \
    && mkdir -p data/uploads data/vector_index logs /home/app/.cache/huggingface \
    && chown -R app:app /app /home/app
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=4)"

# One worker: the rate limiter and the BM25 index live in process memory.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
