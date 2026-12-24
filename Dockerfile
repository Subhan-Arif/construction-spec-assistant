
FROM python:3.14-slim

# Set the working directory inside the container
WORKDIR /app

# Prevent Python from creating bytecode files
ENV PYTHONDONTWRITEBYTECODE=1

# Display Python logs immediately
ENV PYTHONUNBUFFERED=1

# Install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application files
COPY config.py .
COPY main.py .
COPY grounded_answer.py .
COPY logging_config.py .
COPY pdf_reader.py .
COPY semantic_search.py .

COPY frontend/ ./frontend/

# Start the FastAPI application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
