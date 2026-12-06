FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Azure Container Apps ingress targets port 80 by default
EXPOSE 80

CMD ["flask", "--app", "app", "run", "--host=0.0.0.0", "--port=80"]
