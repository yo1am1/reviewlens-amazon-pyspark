FROM python:3.12-slim

# Spark needs a Java runtime (17 or 21) and `ps`
RUN apt-get update \
    && apt-get install -y --no-install-recommends default-jre-headless procps \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8501 8888
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.headless=true"]
