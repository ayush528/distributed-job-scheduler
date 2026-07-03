FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /scheduler

RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install backend requirements (shared models available via volume at runtime)
COPY backend/requirements.txt /backend_requirements.txt
RUN pip install --no-cache-dir -r /backend_requirements.txt

# Install scheduler requirements
COPY scheduler/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy scheduler app
COPY scheduler/. .

CMD ["python", "-m", "app.main"]
