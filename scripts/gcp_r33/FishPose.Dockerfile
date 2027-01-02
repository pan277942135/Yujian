# Build context contains the three named Web files and the public origin certificate only.
FROM asia-east1-docker.pkg.dev/project-9ed80efd-dc7c-4960-b6b/yujian-r3/yujian-r32-web@sha256:227e743be021cf6c58c9539447e097019e9ce9fb56c94c12b565c55e37b0b3e1
COPY main.py fishpose.py login.js link.pem /srv/web/
USER 65532:65532
