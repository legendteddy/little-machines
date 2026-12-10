# SPDX-License-Identifier: GPL-3.0-or-later
"""Serve only the explicit private Lab assets on loopback."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parent
STATIC = {'/': ('converter-ui/index.html', 'text/html'), '/style.css': ('converter-ui/style.css', 'text/css'), '/zip.mjs': ('converter-ui/zip.mjs', 'text/javascript'), '/xlsx.mjs': ('converter-ui/xlsx.mjs', 'text/javascript'), '/delimited.mjs': ('converter-ui/delimited.mjs', 'text/javascript'), '/delimited.worker.mjs': ('converter-ui/delimited.worker.mjs', 'text/javascript'), '/raster.mjs': ('converter-ui/raster.mjs', 'text/javascript'), '/raster.worker.mjs': ('converter-ui/raster.worker.mjs', 'text/javascript'), '/app.mjs': ('converter-ui/app.mjs', 'text/javascript'), '/operations.mjs': ('converter-ui/operations.mjs', 'text/javascript'), '/svg-output.mjs': ('converter-ui/svg-output.mjs', 'text/javascript'), '/dxf-inspect.mjs': ('converter-ui/dxf-inspect.mjs', 'text/javascript'), '/qa-q03/build-identity.mjs': ('converter-ui/qa-q03/build-identity.mjs', 'text/javascript'), '/cad-reuse/hybrid.mjs': ('cad-reuse/hybrid.mjs', 'text/javascript'), '/worker.mjs': ('converter-ui/worker.mjs', 'text/javascript'), '/dxf-svg/dxf-svg.mjs': ('dxf-svg/dxf-svg.mjs', 'text/javascript'), '/svg-dxf/svg-dxf.mjs': ('svg-dxf/svg-dxf.mjs', 'text/javascript')}
for name in ("xlsx-archive", "xlsx-import"):
    STATIC[f"/{name}.mjs"]=(f"converter-ui/{name}.mjs","text/javascript")
PATHS = {key:(EXPERIMENTS/value[0],value[1]) for key,value in STATIC.items()}
for name in ("load-assets.mjs","asset-loader.worker.mjs"):
    PATHS["/cad-reuse/"+name] = (HERE/name,"text/javascript")
for name in ("availability.mjs","craft.js","craft_bg.wasm","acadrust.js","acadrust_bg.wasm"):
    if (HERE/"dist"/name).is_file():
        PATHS["/cad-reuse/dist/"+name] = (HERE/"dist"/name,"application/wasm" if name.endswith(".wasm") else "text/javascript")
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
        self.send_header("Content-Security-Policy",CSP.replace("connect-src 'none'","connect-src 'self'") if path.endswith("/asset-loader.worker.mjs") else CSP)
        self.send_header("X-Content-Type-Options","nosniff")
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
