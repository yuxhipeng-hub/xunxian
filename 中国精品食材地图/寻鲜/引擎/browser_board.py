"""Serve the current workbench on a private, short-lived IPv4 loopback origin."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import secrets
import threading
import time

from buyer_data import render_board
from desktop import columns_snapshot
from providers import ApiError
from settings import Settings
from vault import VaultError


BRIDGE="""<script>
window.xunxianBrowser={
 addEventListener(_,fn){
  this.emit=data=>fn({data})
  this.emit({ready:true,config:__CONFIG__})
 },
 async postMessage(packet){
  try{
   const res=await fetch('lookup',{method:'POST',redirect:'error',cache:'no-store',
    headers:{'Content-Type':'application/json','X-Workspace':'__SESSION__'},body:JSON.stringify(packet)})
   if(!res.ok)throw Error('Connection')
   const reader=res.body.pipeThrough(new TextDecoderStream()).getReader()
   let rest=''
   while(true){
    const {value,done}=await reader.read()
    if(done)break
    const lines=(rest+value).split('\\n')
    rest=lines.pop()
    for(const line of lines){const data=JSON.parse(line);this.emit(data);if(data.done)return}
   }
   throw Error('Incomplete')
  }catch{this.emit({done:true,error:'本机工作台连接中断，请重新打开。'})}
 }
}
window.openPanel=screen=>{
 if(screen==='settings')pop('检索连接','<p>模型、搜索与正文使用本机工作台配置。请在寻鲜桌面程序中管理连接。</p>',btn('close','完成'),'smallmodal')
}
</script>"""


class Board(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def start(self,kind):
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"frame-ancestors 'none'")
        self.end_headers()
        self.server.seen=time.monotonic()

    def valid(self,suffix=''):
        return self.headers.get('Host')==self.server.host and self.path==self.server.root+suffix

    def do_GET(self):
        if not self.valid():
            return self.send_error(404)
        s=Settings()
        html=render_board(columns_snapshot(),s.last,history=s.history)
        config=json.dumps(s.board_state(),ensure_ascii=False).replace('<',r'\u003c')
        script=BRIDGE.replace('__CONFIG__',config).replace('__SESSION__',self.server.token)
        html=html.replace("connect-src 'none'","connect-src 'self'",1).replace('<body data-theme="light">','<body data-theme="light">'+script,1)
        if any(p['key'] and p['key'] in html for p in s.config['profiles']):
            return self.send_error(500)
        self.start('text/html')
        self.wfile.write(html.encode())

    def do_POST(self):
        if (not self.valid('lookup') or self.headers.get('Origin')!='http://'+self.server.host
                or self.headers.get('X-Workspace')!=self.server.token
                or self.headers.get_content_type()!='application/json'):
            return self.send_error(403)
        length=self.headers.get('Content-Length','')
        if not length.isdigit() or not 0<int(length)<=16000:
            return self.send_error(400)
        packet=json.loads(self.rfile.read(int(length)))
        if not isinstance(packet,dict) or packet.get('action')!='lookup':
            return self.send_error(403)
        self.start('application/x-ndjson')
        def emit(**msg):
            self.wfile.write((json.dumps(msg,ensure_ascii=False)+'\n').encode())
            self.wfile.flush()
        if not self.server.busy.acquire(blocking=False):
            return emit(done=True,error='另一轮检索尚未结束。')
        try:
            result=Settings().lookup(packet.get('data'),columns_snapshot(),lambda msg:emit(progress=msg))
            emit(done=True,result=result)
        except (ApiError,VaultError) as exc:
            emit(done=True,error=str(exc))
        except Exception:
            emit(done=True,error='本机检索未完成，请检查连接。')
        finally:
            self.server.busy.release()


def serve():
    with ThreadingHTTPServer(('127.0.0.1',0),Board) as server:
        server.host='127.0.0.1:'+str(server.server_port)
        server.root='/'+secrets.token_urlsafe(22)+'/'
        server.token=secrets.token_urlsafe(28)
        server.busy=threading.Lock()
        server.seen=time.monotonic()
        info=Path(__file__).resolve().parents[3]/'tmp'/'lookup-tests'/'current-browser.txt'
        info.parent.mkdir(parents=True,exist_ok=True)
        info.write_text('http://'+server.host+server.root+'#fruit',encoding='ascii')
        server.timeout=5
        while time.monotonic()-server.seen<7200 or server.busy.locked():
            server.handle_request()


if __name__=='__main__':
    serve()
