# SPDX-License-Identifier: GPL-3.0-or-later
"""Serve only the explicit private Lab assets on loopback."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
STATIC = {'/': ('converter-ui/index.html', 'text/html'), '/style.css': ('converter-ui/style.css', 'text/css'), '/app.mjs': ('converter-ui/app.mjs', 'text/javascript'), '/operations.mjs': ('converter-ui/operations.mjs', 'text/javascript'), '/svg-output.mjs': ('converter-ui/svg-output.mjs', 'text/javascript'), '/dxf-inspect.mjs': ('converter-ui/dxf-inspect.mjs', 'text/javascript'), '/qa-q03/build-identity.mjs': ('converter-ui/qa-q03/build-identity.mjs', 'text/javascript'), '/cad-reuse/hybrid.mjs': ('cad-reuse/hybrid.mjs', 'text/javascript'), '/worker.mjs': ('converter-ui/worker.mjs', 'text/javascript'), '/dxf-svg/dxf-svg.mjs': ('dxf-svg/dxf-svg.mjs', 'text/javascript'), '/svg-dxf/svg-dxf.mjs': ('svg-dxf/svg-dxf.mjs', 'text/javascript')}
PATHS = {key:(EXPERIMENTS/value[0],value[1]) for key,value in STATIC.items()}
for name in ("availability.mjs","craft.js","craft-bytes.mjs","acadrust.js","acadrust-bytes.mjs"):
    if (HERE/"dist"/name).is_file():
        PATHS["/cad-reuse/dist/"+name] = (HERE/"dist"/name,"text/javascript")
CSP = "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; worker-src 'self'; img-src blob:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if self.server.requests is not None:
            self.server.requests.append(path)
        if path not in PATHS:
            self.send_error(404)
            return
        file,mime = PATHS[path]
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Security-Policy",CSP)
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(file.read_bytes())
    def log_message(self,*args):
        pass


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args=parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        server.requests=None
        print(f"http://127.0.0.1:{server.server_port}/?hybrid=1",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
