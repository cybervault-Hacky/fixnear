import ssl,threading,http.client
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
class Proxy(BaseHTTPRequestHandler):
 protocol_version='HTTP/1.1'
 def log_message(self,*a): pass
 def do_GET(self): self.proxy()
 def do_POST(self): self.proxy()
 def do_PUT(self): self.proxy()
 def do_DELETE(self): self.proxy()
 def do_PATCH(self): self.proxy()
 def do_OPTIONS(self): self.proxy()
 def proxy(self):
  conn=http.client.HTTPConnection('127.0.0.1',self.server.target,timeout=120)
  body=self.rfile.read(int(self.headers.get('content-length','0')))
  headers={k:v for k,v in self.headers.items() if k.lower() not in ['connection','transfer-encoding']}
  headers['X-Forwarded-Proto']='https';headers['X-Forwarded-Host']=self.headers.get('Host')
  conn.request(self.command,self.path,body,headers);res=conn.getresponse()
  self.send_response(res.status)
  for k,v in res.getheaders():
   if k.lower() not in ['connection','transfer-encoding','content-length']:self.send_header(k,v)
  self.send_header('Connection','close');self.end_headers()
  try:
   while data:=res.read1(65536):self.wfile.write(data);self.wfile.flush()
  except (BrokenPipeError,ConnectionResetError):pass
  finally:conn.close();self.close_connection=True
ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain('/tmp/fixnear-phase13-closure/tls/cert.pem','/tmp/fixnear-phase13-closure/tls/key.pem')
for port,target in [(3443,3456),(8443,8765)]:
 server=ThreadingHTTPServer(('0.0.0.0',port),Proxy);server.target=target;server.socket=ctx.wrap_socket(server.socket,server_side=True);threading.Thread(target=server.serve_forever,daemon=True).start()
print('Strict TLS proxies ready',flush=True)
threading.Event().wait()
