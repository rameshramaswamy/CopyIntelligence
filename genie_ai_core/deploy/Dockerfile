# Stage 1: Builder
FROM python:3.11-slim as builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 2: Runner
FROM python:3.11-slim

WORKDIR /app

# Create non-root user for security
RUN useradd -m -u 1000 genie
USER genie

COPY deploy/pre_start.py /app/pre_start.py
# Copy installed packages
COPY --from=builder /install /usr/local
COPY . .

# Environment Defaults
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Run with Gunicorn (Process Manager) + Uvicorn (Worker)
CMD ["bash", "-c", "python pre_start.py && gunicorn src.main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000"]