FROM yujian-r33-read:local
WORKDIR /writer
COPY core.py writer.py target.py targets.json ./
USER 65532:65532
CMD ["uvicorn","writer:app","--host","0.0.0.0","--port","8080","--no-access-log","--no-proxy-headers","--no-server-header"]
