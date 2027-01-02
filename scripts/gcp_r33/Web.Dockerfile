FROM yujian-r33-read:local
COPY index.html ui.js style.css reader.py target.py targets.json /srv/
COPY web/main.py web/bridge.py web/fishpose.py web/mobile.py web/login.js /srv/web/
USER 65532:65532
