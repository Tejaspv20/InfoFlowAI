# Use a lightweight official Python runtime as a parent image
FROM python:3.11-slim

# Set environment variables:
# Prevent Python from writing .pyc files to disc
ENV PYTHONDONTWRITEBYTECODE=1
# Prevent Python from buffering stdout/stderr
ENV PYTHONUNBUFFERED=1

# Set the working directory in the container
WORKDIR /app

# Install system dependencies (build-essential for compiling any native extensions)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy the requirements file first to take advantage of Docker caching
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download the Sentence Transformers embedding model so it's baked into the image.
# This prevents downloading it during application startup, which improves boot time and reliability.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Copy the rest of the application files
COPY . .

# Expose the application port
EXPOSE 9000

# Run the backend server
CMD ["python", "app.py"]
