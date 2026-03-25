# --- NexHub Docker Image ---
# Base image with Python 3.10
FROM python:3.10-slim

# Install system dependencies
# ffmpeg is essential for NexTube to handle high-quality video merges (yt-dlp)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY . .

# Expose Flask's internal port
EXPOSE 5000

# Start NexHub AI Suite
CMD ["python", "app.py"]
