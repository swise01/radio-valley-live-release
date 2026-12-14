FROM python:3.12-alpine
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY app/ /app/
RUN pip install --no-cache-dir -r calendar-requirements.txt
COPY run_app.py /app/run_app.py
CMD ["python", "/app/run_app.py"]
