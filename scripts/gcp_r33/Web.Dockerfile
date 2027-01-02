FROM yujian-r33-read:local
COPY index.html ui.js style.css reader.py /srv/
COPY web/main.py web/bridge.py /srv/web/
USER 65532:65532
