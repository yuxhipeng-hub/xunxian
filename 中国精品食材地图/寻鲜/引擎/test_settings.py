"""All connection tests run against synthetic providers and a temporary vault."""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import secrets
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
from unittest.mock import patch
from providers import ApiError, Gateway,validate_profile,NoRedirect,send
from settings import Settings
from vault import Vault,VaultError

def dummy():
    return 'dummy_'+secrets.token_hex(18)


@unittest.skipUnless(os.name=='nt','requires Windows DPAPI')
class TestSettings(unittest.TestCase):
    def setUp(self):
        self.folder=TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.vault=Vault(self.folder.name)
        self.sent=[]
        self.settings=Settings(self.vault,self.emulate)
        self.model_key=dummy()
        self.web_key=dummy()

    def emulate(self,profile,path,body,timeout):
        payload=json.loads(body)
        self.sent.append((profile['key'],path,body.decode()))
        if path=='/chat/completions':
            self.assertNotIn('thinking',payload)
            obj={'ok':True} if 'ping' in payload['messages'][1]['content'] else {'queries':['全国 水果 采摘']}
            return {'choices':[{'message':{'content':json.dumps(obj)},'finish_reason':'stop'}]}
        if path=='/extract':
            return {'results':[{'url':payload['urls'][0],'raw_content':'# 测试发布标题\n正文'}]}
        return {'results':[]}

    def do(self,action,**data):
        return self.settings.handle(action,{'revision':self.settings.state()['revision'],**data})

    def create(self):
        a=self.do('save',kind='compatible',url='https://model.example.com/v1',model='model/name',
                  label='测试模型',key=self.model_key)['profiles'][0]
        b=self.do('save',kind='tavily',label='搜索',key=self.web_key)['profiles'][1]
        self.do('assign',id=a['id'])
        self.do('assign',id=b['id'])
        return a,b

    def test_configuration_is_ciphertext_after_restart(self):
        self.create()
        stored=(self.vault.path/'connections.bin').read_bytes()
        self.assertNotIn(self.model_key.encode(),stored)
        self.assertNotIn(b'model.example',stored)
        public=Settings(Vault(self.vault.path)).state()
        self.assertNotIn(self.model_key,json.dumps(public))
        self.assertNotIn(self.web_key,json.dumps(public))
        self.assertEqual(public['routes'],self.settings.state()['routes'])
        self.assertEqual(self.vault.read('connections')['profiles'][1]['key'],self.web_key)
        self.assertEqual(self.sent,[])

    def test_invalid_vault_does_not_reset(self):
        self.create()
        f=self.vault.path/'connections.bin'
        old=f.read_bytes()[:-6]
        f.write_bytes(old)
        with self.assertRaises(VaultError):
            Settings(self.vault)
        self.assertEqual(f.read_bytes(),old)

    def test_separate_receivers_and_local_note(self):
        a,b=self.create()
        self.do('enable',enabled=True)
        self.do('test',id=b['id'],confirmed=True)
        note='内部参考-示例报价-34'
        self.do('search',task='寻找本月成熟的水果',note=note,confirmed=True)
        self.assertIn('/search',[c[1] for c in self.sent])
        self.assertIn('/extract',[c[1] for c in self.sent])
        self.assertIn('/chat/completions',[c[1] for c in self.sent])
        for key,path,body in self.sent:
            self.assertEqual(key,self.model_key if path=='/chat/completions' else self.web_key)
            for word in (note,self.model_key,self.web_key):
                self.assertNotIn(word,body)
        self.assertEqual(Settings(self.vault).last['privateNote'],note)
        self.assertNotIn(note.encode(),(self.vault.path/'last.bin').read_bytes())
        self.do('forget')
        self.assertIsNone(Settings(self.vault).last)

    def test_no_online_default_and_no_calls_after_disabling(self):
        a,b=self.create()
        self.do('enable',enabled=True)
        self.do('enable',enabled=False)
        with self.assertRaises(ApiError):
            self.do('search',confirmed=True,task='公开需求')
        with self.assertRaises(ApiError):
            self.do('test',id=a['id'],confirmed=True)
        self.assertFalse(self.sent)

    def test_unconfirmed_invalid_or_sensitive_not_sent(self):
        self.create()
        self.do('enable',enabled=True)
        for text in ('采购 '+self.model_key,'联系 test@example.org','手机号13812345678'):
            with self.assertRaises(ApiError):
                self.do('search',confirmed=True,task=text)
        with self.assertRaises(ApiError):
            self.do('search',confirmed=False,task='公开需求')
        with self.assertRaises(ApiError):
            self.settings.handle('search',{'confirmed':True,'revision':0,'task':'公开需求'})
        self.assertFalse(self.sent)

    def test_new_address_cannot_inherit_key(self):
        a,b=self.create()
        with self.assertRaises(ApiError):
            self.do('save',**{**a,'url':'https://other.example.com/v1'})
        self.do('save',**{**a,'label':'新名称'})
        self.assertEqual(self.vault.read('connections')['profiles'][0]['key'],self.model_key)
        self.do('save',**{**a,'url':'https://other.example.com/v1','key':dummy()})
        self.assertFalse(self.settings.state()['routes']['chat'])
        self.assertNotIn(self.model_key,json.dumps(self.vault.read('connections')))

    def test_delete_clears_references_and_no_fallback(self):
        a,b=self.create()
        self.do('delete',id=b['id'])
        self.assertEqual(self.settings.state()['routes'],{'chat':a['id'],'search':'','fetch':''})
        self.assertNotIn(self.web_key,json.dumps(self.vault.read('connections')))
        with self.assertRaises(ApiError):
            self.do('bind',routes={'search':a['id']})
        self.assertFalse(self.sent)

    def test_local_never_sends_key(self):
        p=self.do('save',kind='local',url='http://localhost:11434/v1',label='本机模型',
                  model='local-1',key=self.model_key)['profiles'][0]
        self.assertFalse(p['hasKey'])
        self.assertTrue(self.do('test',id=p['id'],confirmed=True)['checks'][0]['ok'])
        self.assertEqual(self.sent[0][0],'')


class AdapterTest(unittest.TestCase):
    def test_local_model_http_and_redirect(self):
        received=[]
        class Loopback(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_POST(self):
                req=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                received.append((self.path,self.headers.get('Authorization'),req['model']))
                if req['model']=='redirect':
                    self.send_response(302)
                    self.send_header('Location','/other')
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'choices':[{'message':{'content':'{"ok":true}'}}]}).encode())
            def do_GET(self):
                received.append(self.path)
                self.send_error(404)
        with HTTPServer(('127.0.0.1',0),Loopback) as server:
            worker=Thread(target=server.serve_forever,args=(0.02,),daemon=True)
            worker.start()
            try:
                address='http://127.0.0.1:'+str(server.server_port)+'/v1'
                p=validate_profile(dict(kind='local',url=address,label='本机测试',model='ready'))
                g=Gateway({'chat':p})
                self.assertTrue(g.ask('JSON',{'test':'ping'})['ok'])
                p['model']='redirect'
                with self.assertRaisesRegex(ApiError,'重定向'):
                    g.ask('JSON',{'test':'ping'})
                self.assertEqual(received,[('/v1/chat/completions',None,x) for x in ('ready','redirect')])
            finally:
                server.shutdown()
                worker.join()

    def test_bad_endpoints(self):
        for url in ['http://model.example.org','https://user:password@api.example.org',
                    'https://host.example.org?key=value','https://example.org/../../test','https://127.0.0.1/v1',
                    'https://api.example.org/chat/completions','file:///abc','https://example.org:98999']:
            with self.assertRaises(ApiError):
                validate_profile(dict(kind='compatible',url=url,model='m',label='n',key=dummy()))
        with self.assertRaises(ApiError):
            validate_profile(dict(kind='local',url='http://remote.example.org:80',model='m',label='n'))
        self.assertIsNone(NoRedirect().redirect_request(None,None))

    def test_deepseek_routes(self):
        key='sk-'+secrets.token_hex(17)
        p=validate_profile(dict(kind='deepseek',url='https://other.example.org',label='D',key=key,model='my-model'))
        self.assertEqual(p['url'],'https://api.deepseek.com/v1')
        def emulate(profile,path,body,timeout):
            self.assertNotIn(key.encode(),body)
            if path=='/tools/search':
                return dict(results=[])
            if path=='/tools/fetch':
                return dict(content='正文')
            payload=json.loads(body)
            self.assertEqual(payload['model'],'my-model')
            self.assertTrue(payload['thinking'])
            return dict(choices=[dict(message=dict(content='{"ok":true}'))])
        g=Gateway(dict(chat=p,search=p,fetch=p),emulate)
        self.assertEqual(g.search('草莓'),[])
        self.assertEqual(g.fetch('https://www.example.org/')['content'],'正文')
        self.assertTrue(g.ask('test',{})['ok'])

    def test_safe_errors(self):
        key=dummy()
        p=validate_profile(dict(kind='compatible',url='https://example.org',model='m',label='n',key=key))
        for behavior in (lambda *a:dict(value=key),lambda *a:(_ for _ in ()).throw(HTTPError(p['url'],401,key,{},None))):
            g=Gateway(dict(chat=p),behavior)
            with self.assertRaises(ApiError) as err:
                g.ask('test',{})
            self.assertNotIn(key,str(err.exception))

    def test_headers(self):
        key=dummy()
        with patch('providers.build_opener') as opener:
            opener.return_value.open.return_value.__enter__.return_value.read.return_value=b'{}'
            send(dict(url='https://example.org',key=key),'/chat/completions',b'{}',1)
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_header('Authorization'),'Bearer '+key)
            self.assertNotIn(key,req.full_url)
            self.assertNotIn(key.encode(),req.data)
