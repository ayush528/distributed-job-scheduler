FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /worker

RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install backend requirements first (shared models are available at runtime via volume)
COPY backend/requirements.txt /backend_requirements.txt
RUN pip install --no-cache-dir -r /backend_requirements.txt

# Install worker-specific requirements
COPY worker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy worker app
COPY worker/. .

CMD ["python", "-m", "app.main"]
