# Python with what the graph's API and tools need. The code itself is mounted by
# ../docker-compose.yml, so a change in the repository needs no new image.
FROM python:3.11-slim
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
CMD ["python", "-m", "api"]
