FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.lock .
RUN pip install --no-cache-dir --no-deps -r requirements.lock && pip check
COPY extra.lock .
RUN pip install --no-cache-dir --no-deps -r extra.lock && pip check
COPY reader.py index.html ui.js style.css ./
COPY web ./web
USER 65532:65532
CMD ["sh","-c","exec uvicorn web.main:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log --no-proxy-headers --no-server-header"]
