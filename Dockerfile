# Multi-stage CPU-optimized Dockerfile for AfrikLingo on Contabo VPS
FROM python:3.10-slim

# Prevent interactive prompts during apt install
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Install required system packages: ffmpeg, audio libraries, build-essential
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    libsndfile1-dev \
    git \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install CPU-only PyTorch first (drastically reduces image size from ~6GB to ~1.2GB)
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir torch torchaudio --index-url https://download.pytorch.org/whl/cpu

# Copy and install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Ensure storage directories exist
RUN mkdir -p audio video models/kalabari_stt models/kalabari_tts models/kalabari_translation

# Set default CPU threads for Contabo
ENV STT_DEVICE=cpu
ENV STT_COMPUTE_TYPE=int8
ENV TTS_DEVICE=cpu
ENV TRANSLATION_DEVICE=cpu
ENV STT_CPU_THREADS=4

EXPOSE 7000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:7000/ || exit 1

CMD ["python", "main.py"]
