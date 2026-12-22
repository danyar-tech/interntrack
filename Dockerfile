FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Run as a normal user, not root. Only /data is writable.
RUN useradd --create-home appuser && mkdir /data && chown appuser /data
USER appuser
# 0.0.0.0 = reachable from outside the container
ENV HOST=0.0.0.0 DATA_DIR=/data PYTHONUNBUFFERED=1
EXPOSE 5000
CMD ["python", "app.py"]
