FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "flask>=3.0,<4" "gunicorn>=22"
COPY . .
ENV TOEFL_DATA=/data PYTHONUNBUFFERED=1
EXPOSE 8000
# tek worker + thread: açılışta veritabanı tohumlama yarışını önler
CMD ["gunicorn", "-b", "0.0.0.0:8000", "-w", "1", "--threads", "4", "--timeout", "60", "app:app"]
