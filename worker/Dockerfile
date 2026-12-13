FROM python:3.13-slim

WORKDIR /app

COPY requirements.list .
RUN pip install --no-cache-dir -r requirements.list

COPY . .

CMD ["python", "-u", "worker.py"]
