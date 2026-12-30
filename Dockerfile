# hermes18 · 短链接管理器
FROM python:3.14-slim

WORKDIR /app

ENV HOST=0.0.0.0 \
    PORT=18018 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt "gunicorn>=22.0"

COPY app.py ./
COPY templates ./templates
COPY favicon.ico favicon.png icon.ico icon.png ./

RUN mkdir -p /app/data

VOLUME /app/data
EXPOSE 18018

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s \
  CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','18018')+'/favicon.ico',timeout=4)" || exit 1

CMD ["gunicorn", "--workers", "2", "--threads", "4", "--bind", "0.0.0.0:18018", "app:app"]
