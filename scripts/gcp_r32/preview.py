"""Owner workstation only. No cloud credentials are sent to browser JavaScript."""

import http.client, subprocess, threading, time, re, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


def cli(*args):
    return subprocess.check_output(
        ["gcloud", "--project=project-9ed80efd-dc7c-4960-b6b", *args], text=True
    ).strip()


local = "127.0.0.1:8232"


class Preview(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if (
            self.headers.get("Host") != local
            or self.headers.get("Sec-Fetch-Site") not in ("none", "same-origin")
            or not self.path.startswith("/admin/")
            or len(self.path) > 2048
            or time.monotonic() > deadline
        ):
            return self.send_error(403)
        logout = self.command == "POST"
        if logout and (
            self.path != "/admin/logout"
            or self.headers.get("X-R32-Action") != "logout"
            or self.headers.get("Origin") != "http://" + local
        ):
            return self.send_error(403)
        conn = http.client.HTTPSConnection(host, timeout=60)
        try:
            headers = {"Authorization": "Bearer " + token, "X-R32-Identity": token}
            if logout:
                headers["X-R32-Action"] = "logout"
            conn.request(self.command, self.path, headers=headers)
            res = conn.getresponse()
            data = res.read(2000001)
            if len(data) > 2000000:
                return self.send_error(502)
            self.send_response(res.status)
            for key in [
                "Content-Type",
                "Content-Security-Policy",
                "Clear-Site-Data",
                "Referrer-Policy",
                "X-Content-Type-Options",
            ]:
                if res.getheader(key):
                    self.send_header(key, res.getheader(key))
            self.send_header("Cache-Control", "private, no-store")
            self.end_headers()
            self.wfile.write(data)
        finally:
            conn.close()
            if logout:
                self.server.shutdown()

    do_POST = do_GET


if __name__ == "__main__":
    url = cli(
        "run",
        "services",
        "describe",
        "yujian-r32-admin",
        "--region=asia-east1",
        "--format=value(status.url)",
    )
    if not re.fullmatch(
        r"https://yujian-r32-admin-[a-z0-9-]+\.a\.run\.app|https://yujian-r32-admin-675975160410\.asia-east1\.run\.app",
        url,
    ):
        raise SystemExit("Unexpected service URL")
    host = urlsplit(url).hostname
    token = cli("auth", "print-identity-token")
    deadline = time.monotonic() + 2700
    with ThreadingHTTPServer(("127.0.0.1", 8232), Preview) as server:
        print("http://" + local + "/admin/")
        webbrowser.open("http://" + local + "/admin/")
        server.serve_forever()
