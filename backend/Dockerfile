FROM python:3.9

WORKDIR /app

# Copy entire project so backend can import algorithms/ and benchmark/
COPY . .

# Install backend-specific dependencies
RUN pip install --no-cache-dir -r backend/requirements.txt

# Also install root requirements (for algorithm/benchmark imports)
RUN pip install --no-cache-dir -r requirements.txt

EXPOSE 8001

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8001"]
