"""Runner-local TLS gateway and synthetic signed-JWT identity verifier.

No authentication bypass: the identity endpoint verifies RSA signatures/claims,
FastAPI independently fetches the public JWKS and verifies the same JWT.
"""

import json
import os
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import jwt

root = Path(os.environ["PHASE15_CI_TEMP"])
if not root.is_dir() or root.is_symlink() or not str(root).startswith("/tmp/"):
    raise RuntimeError("Refusing non-private identity configuration")
identity = json.loads((root / "identity.json").read_text(encoding="utf-8"))
key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(identity["jwk"]))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request()

    def do_PUT(self):
        self.handle_request()

    def do_DELETE(self):
        self.handle_request()

    def do_PATCH(self):
        self.handle_request()

    def handle_request(self):
        if self.server.server_port == 3444:
            if self.path == "/auth/v1/.well-known/jwks.json" and self.command == "GET":
                return self.reply(200, {"keys": [identity["jwk"]]})
            if self.path == "/auth/v1/user" and self.command == "GET":
                try:
                    scheme, token = self.headers.get("Authorization", "").split(" ", 1)
                    if scheme.lower() != "bearer":
                        raise ValueError("Bearer required")
                    claims = jwt.decode(token, key, algorithms=["RS256"],
                                        audience="authenticated", issuer=identity["issuer"],
                                        options={"require": ["sub", "exp", "iat", "iss", "aud"]})
                    if claims["sub"] not in identity["users"].values():
                        raise ValueError("Unknown synthetic account")
                except (ValueError, jwt.PyJWTError):
                    return self.reply(401, {"error": "unauthorized"})
                return self.reply(200, {"id": claims["sub"], "email": None})
            return self.reply(404, {"error": "not_found"})
        target = 3000 if self.server.server_port == 3443 else 8000
        length = int(self.headers.get("Content-Length", "0"))
        if length > 11_000_000:
            return self.reply(413, {"error": "too_large"})
        body = self.rfile.read(length) if length else None
        hop = {"host", "connection", "content-length", "transfer-encoding", "keep-alive"}
        headers = {name: value for name, value in self.headers.items() if name.lower() not in hop}
        headers.update({"X-Forwarded-Host": f"localhost:{self.server.server_port}",
                        "X-Forwarded-Proto": "https", "Host": f"localhost:{target}"})
        req = Request(f"http://127.0.0.1:{target}{self.path}", data=body,
                      method=self.command, headers=headers)
        try:
            response = urlopen(req, timeout=35)
        except HTTPError as exc:
            response = exc
        except URLError:
            return self.reply(502, {"error": "upstream_unavailable"})
        with response:
            content = response.read()
            self.send_response(response.status)
            for name, value in response.headers.items():
                if name.lower() not in {"connection", "transfer-encoding", "content-length", "keep-alive"}:
                    self.send_header(name, value)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        # Never log URLs or auth headers, tokens or private identifiers.
        pass


servers = []
for port in (3443, 3444, 3445):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(str(root / "server.crt"), str(root / "server.key"))
    server.socket = context.wrap_socket(server.socket, server_side=True)
    servers.append(server)
for server in servers[:-1]:
    threading.Thread(target=server.serve_forever, daemon=True).start()
servers[-1].serve_forever()
