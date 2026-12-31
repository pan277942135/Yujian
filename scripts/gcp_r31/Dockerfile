FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /srv
COPY scripts/gcp_r31/requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && pip check
COPY scripts/gcp_r31/gateway.py scripts/gcp_r31/
COPY docs/backend/gcp-r31/routes.csv docs/backend/gcp-r31/
RUN chmod 0444 scripts/gcp_r31/gateway.py docs/backend/gcp-r31/routes.csv
USER 65532:65532
CMD ["uvicorn","scripts.gcp_r31.gateway:app","--host","0.0.0.0","--port","8080","--no-access-log","--no-proxy-headers","--lifespan","off","--log-level","critical"]
