FROM python:3.12-alpine
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY app/ /app/
ENV PYTHONPATH=/app/vendor
COPY run_app.py /app/run_app.py
CMD ["python", "/app/run_app.py"]
