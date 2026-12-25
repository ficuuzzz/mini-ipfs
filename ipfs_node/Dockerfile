FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY ipfs_node/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY ipfs_node/ ./ipfs_node/

EXPOSE 8000

CMD ["uvicorn", "ipfs_node.main:app", "--host", "0.0.0.0", "--port", "8000"]