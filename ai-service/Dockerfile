FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf-cache \
    CHROMA_PATH=/data/chroma \
    ANONYMIZED_TELEMETRY=False

WORKDIR /app

# CPU-only PyTorch: on x86 the default wheel pulls ~2-3 GB of CUDA libraries that a
# laptop VM can never use. The extra index serves the slim "+cpu" builds.
COPY requirements.txt .
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

# Bake the embedding model into the image so containers start offline and fast.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY app ./app

RUN useradd --create-home appuser && mkdir -p /data/chroma && chown -R appuser /data /opt/hf-cache
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
