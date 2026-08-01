FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for psycopg2 and general build tools
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev curl && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download the spaCy NLP model used for entity extraction
RUN python -m spacy download en_core_web_sm

# Copy application source code
COPY . .

# Create storage directory for evidence files
RUN mkdir -p storage

EXPOSE 8000

# Run with production-ready settings (adjust workers as needed)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
