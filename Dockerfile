# Dockerfile for VoiceLead (Server and Voice Agent Worker)
FROM python:3.12-slim

# Install system dependencies (including audio libraries and curl)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libasound2-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create application directory
WORKDIR /app

# Create a non-root application user for container security
RUN useradd -m -u 1001 appuser

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Ensure appuser owns the directory and SQLite database can be written
RUN chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose port for FastAPI backend
EXPOSE 8000

# Default command runs the FastAPI server
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
