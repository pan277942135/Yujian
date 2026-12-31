FROM yujian-r33-read:local
COPY ui.js style.css /srv/
COPY web/main.py web/bridge.py /srv/web/
USER 65532:65532
