from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, mimetypes, os, sqlite3
from operations import content, DEFAULT
ROOT = Path(__file__).resolve().parent
FILES = frozenset(('/index.html','/app.js','/curriculum.js','/style.css','/mark.svg','/career-contours.webp','/career-contours-small.webp'))
class Handler(BaseHTTPRequestHandler):
    def do_GET(self): self.serve(True)
    def do_HEAD(self): self.serve(False)
    def serve(self, body):
        from urllib.parse import urlsplit
        try: path=urlsplit(self.path).path
        except ValueError: self.send_error(400); return
        if self.headers.get('Host','') not in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'):
            self.send_error(400); return
        if path=='/healthz': data=b'ok\n'; kind='text/plain; charset=utf-8'
        elif path=='/operations.json':
            try:
                data=(json.dumps(content(DEFAULT),ensure_ascii=False)+'\n').encode('utf-8')
                kind='application/json; charset=utf-8'
            except (OSError,ValueError,sqlite3.Error) as e:
                self.log_error("Operations unavailable: %s",type(e).__name__)
                self.send_error(503); return
        else:
            path='/index.html' if path=='/' else path
            if path not in FILES: self.send_error(404); return
            f=ROOT/path[1:]; data=f.read_bytes()
            kind=mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
            if f.suffix in ('.html','.css','.js'): kind+='; charset=utf-8'
        self.send_response(200)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        if body: self.wfile.write(data)
if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1',int(os.environ.get('CAREER_PORT','8805'))),Handler).serve_forever()
