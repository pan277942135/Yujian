FROM yujian-r33-read:local
WORKDIR /writer
COPY app/admin_r33/ ./
USER 65532:65532
CMD ["uvicorn","writer:app","--host","0.0.0.0","--port","8080","--no-access-log","--no-proxy-headers","--no-server-header"]
