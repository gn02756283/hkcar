# local test server without caching; POST /shot/<name> stores a canvas capture in build/
import http.server,os,sys
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(s): s.send_header('Cache-Control','no-store'); super().end_headers()
    def do_POST(s):
        n=os.path.basename(s.path); d=s.rfile.read(int(s.headers['Content-Length'])); open('build/shot_'+n+'.jpg','wb').write(d); s.send_response(204); s.end_headers()
    def log_message(s,*a): pass
http.server.ThreadingHTTPServer.request_queue_size=64
http.server.ThreadingHTTPServer(('127.0.0.1',int(sys.argv[1]) if len(sys.argv)>1 else 8068),H).serve_forever()
