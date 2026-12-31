FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
ENV REGISTRY_DB_URL=sqlite:///:memory: PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 R3_MOBILE=1
WORKDIR /srv
COPY scripts/gcp_r3/requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && pip check
COPY --chown=65532:65532 app app
COPY --chown=65532:65532 scripts/gcp_r3 scripts/gcp_r3
USER 65532:65532
CMD ["uvicorn","app.mobile:app","--host","0.0.0.0","--port","8080","--no-access-log","--proxy-headers","--forwarded-allow-ips=127.0.0.1"]
