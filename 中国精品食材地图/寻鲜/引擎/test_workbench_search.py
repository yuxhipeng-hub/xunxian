"""Offline contract and integration tests. All providers use a private synthetic transport."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from copy import deepcopy

import buyer_data
import buyer_evidence
import desktop
import explore
from settings import Settings
from providers import ApiError
from vault import Vault
from workbench_search import Focus, GROUPS, global_choices
from usage import estimate
from test_explore import BASE, DAY, DOC, PRED, TASTE
from test_premium import GRADE

REQUESTS=buyer_data.FRONTEND.parent/'04-检索交接'/'请求'
WHO='建德市杨村桥镇草莓未来农场的建德粉霞草莓'
SEASON=WHO+'，2026年立体基质栽培，采收期为11月至12月，供应期为11月至次年2月，最佳赏味期为12月。当地昼夜温差有利于糖分积累。'
PRICE=WHO+'，2026年12月16日特级果批发价为13.5元/斤。'
POLL=WHO+'，2026年12月10日至2026年12月16日去重评价合计20条，好评15条，中评3条，差评2条，负向主题破损2条。'
SCORES=WHO+'，批次A123，百分制，评测方法：同批盲评，样本量20份，品鉴92分，到货85分，禀赋适配90分。'
PREF=WHO+'，江浙沪消费者偏好问卷，有效问卷100份，清甜偏好率90%。'
PRICE2=PRICE.replace('16日','15日').replace('13.5','12')
ADDRESS=WHO+'，生产基地WGS84东经119.28，北纬29.51。'
QUALITY=WHO+'，批次A123，折光仪实测12.6°Bx，品鉴满分5分，感知甜度4.5分，酸度1分，香气4分，汁水感4分，口感细腻。'
SHIPPING=WHO+'，批次A123，一级果冷藏，上海市到货价为39元/公斤。'


def request(prefix):
    return json.loads(next(REQUESTS.glob(prefix+'-*.json')).read_text(encoding='utf8'))


class Clock(datetime):
    @classmethod
    def now(cls,tz=None):
        return cls(2026,12,17,13,0,tzinfo=tz)


class Fixture:
    def __init__(self, folder):
        self.lines=[PRICE,PRICE2,POLL]
        self.rows=[]
        self.calls=[]
        self.fail=False
        self.manager=Settings(Vault(folder),self.transport)
        def send(cmd,**args):
            return self.manager.handle(cmd,dict(revision=self.manager.config['revision'],**args))
        p=send('save',kind='deepseek',label='隔离测试',key='sk-'+'0'*36,model='test')['profiles'][0]
        send('assign',id=p['id'])
        send('enable',enabled=True)

    def transport(self,profile,path,body,timeout):
        if self.fail:
            raise OSError('simulated')
        self.calls.append((path,body.decode()))
        payload=json.loads(body)
        title='建德粉霞草莓与红颜草莓产地核查'
        if path=='/tools/search':
            return dict(results=[dict(url=DOC['url'],date=DOC['stamp'],title=title,authority=3)])
        if path=='/tools/fetch':
            return dict(title=title,content='\n'.join([title,'发布时间 2026-12-16',*self.lines,TASTE*4]))
        assert path=='/chat/completions'
        data=json.loads(payload['messages'][1]['content'])
        if '文档' in data:
            answer=dict(rows=self.rows,citations=[dict(id=1,paragraph=i+3,price=9999,url='file:///bad')
                                                  for i in range(len(self.lines))]+[dict(id=999,paragraph=4)])
        elif '网页' in data:
            answer=dict(ids=[1,1,999])
        else:
            answer=dict(queries=['草莓 建德粉霞 试种','https://evil.example.com','砂糖橘'])
        return dict(choices=[dict(message=dict(content=json.dumps(answer)))])

    def run(self,r,columns=None,**kw):
        return self.manager.lookup(dict(request=r,confirmed=True,revision=self.manager.config['revision'])|kw,
                                   columns,lambda _:None)['board']


class WorkbenchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.columns=desktop.columns_snapshot()

    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.f=Fixture(folder.name)
        clock=patch('settings.datetime',Clock)
        clock.start()
        self.addCleanup(clock.stop)

    def product(self, board):
        return next(p for p in board['products'] if p['owner']=='草莓未来农场')

    def test_all_current_contracts(self):
        products=buyer_data.payload(self.columns,today=DAY)['products']
        routes={}
        for file in REQUESTS.glob('*.json'):
            spec=json.loads(file.read_text(encoding='utf8'))
            f=Focus(spec,products,DAY)
            routes[file.stem.split('-')[0]]=f.route
            if spec.get('productId'):
                self.assertTrue(f.owner)
                self.assertIn(f.owner,f.summary)
            if spec['tags']:
                self.assertIn(spec['market'],f.audience)
        self.assertEqual(len(routes),13)
        self.assertEqual([routes[k] for k in ['A1','A2','A3','B1a','B2b','C3']],['pick','atlas','season','atlas','market','rank'])
        self.assertEqual(self.product(dict(products=products))['selection']['area']['town'],'杨村桥镇')

    def test_global_terms_stay_in_their_own_categories(self):
        spec=dict(schema='xunxian-request-1',section='pick',query='全部食材',
                  year='2026',month=12,asOf='2026-12-17')
        focus=Focus(spec,[],DAY)
        api=Mock()
        groups=global_choices()
        self.assertEqual({cat for cats in GROUPS for cat in cats},
                         {row['path'][0] for row in buyer_evidence.DIRECTORY})
        api.ask.return_value=dict(terms=[groups[0][0],None,'脐橙','冬笋','羊肚菌','大闸蟹','土鸡'])
        terms=focus.plan(api)
        self.assertEqual(len(terms),9)
        self.assertIn(groups[0][0],terms[0])
        for q,base in zip(terms[1:],focus.terms[1:]):
            self.assertEqual(q.split(' after:')[0],base)

    def test_usage_separates_cache_and_web_tools(self):
        calls=[dict(kind='chat',ok=True,prompt_tokens=38260,completion_tokens=1203,
                    total_tokens=39463,prompt_cache_hit_tokens=1536,prompt_cache_miss_tokens=36724),
               dict(kind='chat',ok=False),dict(kind='fetch',ok=False,billable=False)]
        calls += [dict(kind='search',ok=True,billable=True)]*9+[dict(kind='fetch',ok=True,billable=True)]*18
        u=estimate(calls,True)
        self.assertEqual((u['total_tokens'],u['search'],u['fetch']),(39463,9,18))
        self.assertEqual((u['modelCNY'],u['webCNY'],u['estimatedCNY']),('0.08313344','0.135','0.21813344'))
        self.assertEqual(estimate(calls,False)['estimatedCNY'],'0.17656672')

    def test_scoped_discovery_admits_new_product(self):
        self.f.lines=[BASE+GRADE,TASTE]
        self.f.rows=[dict(PRED,product='草莓',variety='红颜')]
        spec=dict(request('A1'),query='草莓',path=['水果','浆果','草莓'],section='pick')
        board=self.f.run(spec)
        p=board['products'][0]
        self.assertEqual(p['owner'],'青禾草莓园')
        self.assertEqual(p['selection']['cultivar'],'红颜')
        self.assertEqual(p['selection']['path'],spec['path'])
        self.assertNotIn('brix',p['quality'])
        self.assertFalse(board['demo'])

    def test_history_merge_sources_and_encryption(self):
        spec=request('B1b')
        spec.update(requirements=dict(cost=999.888,when='2027-03-03'),note='私人测试',area='不能从客户端信任的地址')
        board=self.f.run(spec,self.columns)
        p=self.product(board)
        self.assertEqual([v['price'] for v in p['market']['series']],[24,27])
        self.assertEqual(p['market']['sentiment']['topics'][0]['count'],2)
        self.assertNotIn('cost',p)
        self.assertEqual(board['lookups'][0]['updated'],1)
        self.assertEqual(len(board['lookups'][0]['sources']),3)
        self.assertEqual(sum(path=='/tools/fetch' for path,_ in self.f.calls),1)
        self.assertNotIn('file:///bad',json.dumps(board))
        for forbidden in ('999.888','2027-03-03','私人测试','不能从客户端信任的地址','sk-'+'0'*36,'砂糖橘'):
            self.assertNotIn(forbidden,str(self.f.calls))
        self.f.lines=[SEASON,SCORES,PREF,ADDRESS]
        spec=dict(request('B1a'),section='rank',tags=['清甜'])
        board=self.f.run(spec,self.columns)
        sel=self.product(board)['selection']
        self.assertEqual(sel['harvest'],[11,12])
        self.assertEqual(sel['supply'],[11,12,1,2])
        self.assertEqual(sel['peak'],[12])
        self.assertEqual(sel['metrics']['taste'],92)
        self.assertEqual(sel['preferences'][0]['value'],90)
        self.assertEqual(sel['area']['precision'],'基地')
        self.assertEqual(len(sel['terroir']),1)
        self.f.lines=[QUALITY,SHIPPING]
        board=self.f.run(dict(spec,section='mix'),self.columns)
        self.assertEqual(self.product(board)['cost'],39)
        self.assertEqual(self.product(board)['quality']['brix'],12.6)
        vault=self.f.manager.vault
        self.assertNotIn(WHO.encode(),(vault.path/'board.bin').read_bytes())
        restored=Settings(vault,self.f.transport)
        replay=buyer_data.payload(self.columns,today=DAY,history=restored.history)
        self.assertEqual(board,replay)
        self.assertEqual(self.product(replay)['market']['series'][1]['price'],27)
        self.assertEqual(self.product(replay)['selection']['peak'],[12])
        self.assertFalse(buyer_data.payload(self.columns,today=DAY+timedelta(days=31),history=restored.history)['products'])
        restored.handle('forget',dict(revision=restored.config['revision']))
        self.assertFalse(Settings(vault).history)

    def test_reject_bad_request_without_call(self):
        for change in [dict(query='13812345678'),dict(query='https://example.org'),dict(month=13),dict(tags=['私有']),
                       dict(query='砂糖橘'),dict(productId='forged'),dict(path=['水果','瓜果','西瓜'])]:
            with self.assertRaises(ApiError):
                self.f.run(request('B1b')|change,self.columns)
        with self.assertRaises(ApiError):
            self.f.run(request('B1b'),self.columns,confirmed=False)
        self.f.manager.config['enabled']=False
        with self.assertRaises(ApiError):
            self.f.run(request('B1b'),self.columns)
        self.assertFalse(self.f.calls)

    def test_failed_provider_and_untrusted_body(self):
        board=self.f.run(request('B1b'),self.columns)
        self.f.fail=True
        with self.assertRaises(ApiError):
            self.f.run(request('B1b'),self.columns)
        self.assertEqual(len(self.f.manager.history),1)
        for key,value in [('dateOk',False),('titleOk',False),('status','仅搜索正文'),('authority',1)]:
            h=deepcopy(self.f.manager.history)
            h[0]['docs'][0][key]=value
            b=buyer_data.payload(self.columns,today=DAY,history=h)
            self.assertNotIn('market',self.product(b))
        self.assertTrue(self.product(board)['market'])

    def test_no_unqualified_values(self):
        self.f.lines=[PRICE.replace('批发价','零售价'),PRICE.replace('建德粉霞','红颜'),POLL.replace('20条','21条'),PRICE.replace('草莓未来农场','隔壁农场')]
        p=self.product(self.f.run(request('B1b'),self.columns))
        self.assertNotIn('market',p)
        self.assertNotIn('window',p)
        self.f.lines=[SEASON.replace('最佳赏味期为12月','头茬预计上市'),SEASON.replace('2026','2024'),PREF,QUALITY.replace('批次A123','')]
        p=self.product(self.f.run(dict(request('B1a'),market='北京',tags=['清甜']),self.columns))
        for key in ('peak','metrics','preferences'):
            self.assertNotIn(key,p['selection'])
        self.assertNotIn('brix',p['quality'])

    def test_no_cross_county_batch_or_city(self):
        self.f.lines=[PRICE.replace('建德市','秀洲区'),PREF.replace('江浙沪','北京与上海'),
                      QUALITY,SHIPPING.replace('A123','B765')]
        spec=dict(request('B1a'),section='rank',market='上海',tags=['清甜'])
        p=self.product(self.f.run(spec,self.columns))
        self.assertNotIn('market',p)
        self.assertNotIn('preferences',p['selection'])
        self.assertEqual(p['quality']['batch'],'A123')
        self.assertNotIn('cost',p)

    def test_no_observed_supply_as_peak_or_internal_plan(self):
        self.f.lines=[SEASON.replace('，最佳赏味期为12月','')]
        p=self.product(self.f.run(dict(request('B1a'),section='schedule'),self.columns))
        self.assertEqual(p['selection']['supply'],[11,12,1,2])
        self.assertNotIn('peak',p['selection'])
        self.assertNotIn('window',p)

    def test_nonfruit_reference_does_not_become_fruit(self):
        self.f.lines=['云南松茸采收期为6月至8月，松茸上市需要冷链配送。']
        self.f.rows=[dict(PRED,product='松茸')]
        b=self.f.run(dict(request('A3'),path=['食用菌','山珍','松茸'],query='松茸',section='season'))
        self.assertFalse(b['products'])
        self.assertEqual(len(b['lookups'][0]['sources']),1)
