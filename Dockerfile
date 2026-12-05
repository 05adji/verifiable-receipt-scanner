FROM python:3.11-slim

WORKDIR /app

# Pustaka sistem yang dibutuhkan OpenCV di Linux
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Pasang dependensi Python proyek
RUN pip install --no-cache-dir \
    "pydantic>=2.0" \
    pillow \
    opencv-python-headless \
    rapidocr-onnxruntime \
    google-genai \
    python-dotenv \
    httpx \
    fastapi \
    uvicorn \
    python-multipart \
    streamlit

COPY src/ ./src/
COPY app/ ./app/

EXPOSE 8501

CMD ["python", "-m", "streamlit", "run", "app/streamlit_demo.py", "--server.port=8501", "--server.address=0.0.0.0"]