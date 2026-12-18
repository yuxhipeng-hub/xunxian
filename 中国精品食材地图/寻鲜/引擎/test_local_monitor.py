"""Offline regression for the public data overlay and recurring product checks."""
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy
from local_feeds import load,table_rows,document,save
from local_merge import validate,classify,digest_feeds,amend_projection,BASE,INDEX
from local_cards import parse_card,card_fact,read,plan,step,available
from local_monitor import exclusive,rest
from layer_project import period

URL='http://mtyx.aqsc.org/Home/Tpsj/index?id=wPm%2FuzApZJKg4gGkqg'
NAME='高青菠菜'
CODE='CAQS-MTYX-20230985'
HTML="""<html><body><table><tr><td>产品名称</td><td>高青菠菜</td><td>证书编号</td><td>CAQS-MTYX-20230985</td></tr>
<tr><td>产品类别</td><td>菠菜</td></tr><tr><td>收获时间</td><td>9月下旬至次年5月中下旬</td><td>颁证日期</td><td>2023-12-19</td></tr>
<tr><td>品种名称</td><td>领先2</td><td>主要产地</td><td>山东省淄博市高青县</td></tr>
<tr><td>产品外在特征</td><td>口感柔软滑嫩，味甜。</td></tr>
<tr><th>指标</th><th>参考值</th><th>实测值</th></tr><tr><td>可溶性糖（%）</td><td>88.0</td><td>1.9</td></tr></table></body></html>"""
def item():
    return card_fact(parse_card(HTML,URL,(NAME,CODE)))
class PublicTests(TestCase):
    def test_numbers(self):
        f=item()
        self.assertEqual(f['facts']['sugar'],'可溶性糖1.9%')
        self.assertNotIn('88.',str(f))
        self.assertEqual(f['registered'],'领先2')
        self.assertFalse(validate(f))
    def test_guard(self):
        for pair in [(NAME,CODE+'1'),('上海菠菜',CODE)]:
            with self.assertRaises(ValueError):parse_card(HTML,URL,pair)
        for link in ('http://127.0.0.1/','http://mtyx.aqsc.org:123/Home/Tpsj/index?id=123456',URL+'&key=0',URL+'#injection'):
            with self.assertRaises(ValueError):read(link)
    def test_source(self):
        self.assertEqual(validate(dict(item(),id='lead-44b40dc58c14480316439d54')),'')
        self.assertIn('敏感',validate(dict(item(),title='联系人 13800000000')))
        self.assertIn('来源',validate(dict(item(),url='http://127.0.0.1/')))
    def test_cross_reference(self):
        self.assertIsNone(card_fact(dict(parse_card(HTML,URL),group='西瓜')))
        self.assertIsNone(card_fact(dict(parse_card(HTML,URL),group='澳洲坚果',name='新安巴旦木')))
        self.assertIsNone(card_fact(dict(parse_card(HTML,URL),group='虹鳟鱼',name='日照深海三文鱼')))
        self.assertEqual(classify('乌海葡萄'),'葡萄')
        for n in ('连环湖麻鲢鱼','扎兰屯赤松茸','盘锦碱地柿子','华侨红杨桃'):
            self.assertIsNone(classify(n))
    def test_dates(self):
        self.assertEqual(period('时令 · '+item()['facts']['season']),[9,10,11,12,1,2,3,4,5])
        self.assertEqual(period('10月中下旬至11月上旬'),[10,11])
        self.assertEqual(period('春茬5月上旬至6月上旬，秋茬10月中下旬，越冬茬次年3月下旬至4月下旬'),[3,4,5,6,10])
    def test_queue(self):
        index=[(NAME,'u',CODE),('丰收菠菜','v','CAQS-MTYX-20251111'),('太湖白虾','w','CAQS-MTYX-20235555'),('香山苹果','y','CAQS-MTYX-20236666')]
        q,_=plan(index,{},[],set())
        self.assertNotEqual(classify(q[0][0]),classify(q[1][0]))
        q,_=plan(index,{CODE:{'next':100}},[],set(),50)
        self.assertNotIn(index[0],q)
    def test_cancel(self):
        def news(topic,d):
            return dict(topic=topic,source='名特优新',date=d,url=URL,title=NAME,rows=[['1','山东省','高青县',CODE,NAME]])
        a=[news('公示','2022-12-19'),news('名录','2023-12-19'),news('注销','2025-01-01')]
        feed,_=digest_feeds(a)
        self.assertEqual([r[3] for r in feed['register']],['注销'])
        self.assertEqual(plan([(NAME,'u',CODE)],{},a,set())[0],[])
        self.assertFalse(list(available({CODE:{'card':parse_card(HTML,URL),'name':NAME}},a)))
    def test_failure_keeps_last_good_read(self):
        state={CODE:dict(card=parse_card(HTML,URL),name=NAME,ref=URL)}
        with TemporaryDirectory() as d,patch('local_cards.STATE',Path(d)/'test.gz'),patch('local_cards.read',side_effect=OSError('连接失败')):
            info=step((NAME,URL,CODE),state)
            self.assertEqual(info['status'],'读取失败')
            self.assertTrue(list(available(state,[])))
    def test_lock_and_pause(self):
        with TemporaryDirectory() as d,patch('local_monitor.LOCK',Path(d)/'test'),patch('local_monitor.PAUSE',Path(d)/'test'):
            with exclusive() as ok:
                self.assertTrue(ok)
                with exclusive() as other:self.assertFalse(other)
                self.assertTrue(rest(1))
    def test_overlay_twice(self):
        if not BASE.exists():self.skipTest('无公开基础库')
        c=load(BASE)['catalogue']
        changes={'facts':[item(),item()],'stats':{},'feed':{'register':[],'prices':[]}}
        amend_projection(c,changes)
        n=len(c['discoveries'])
        amend_projection(c,changes)
        self.assertEqual(len(c['discoveries']),n)
        hits=[p for p in c['discoveries'] if p['name']==NAME and p['goods']=='菠菜']
        self.assertEqual(len(hits),1)
        self.assertTrue(hits[0]['lead'].get('localFields'))
        self.assertEqual({p['goods'] for p in c['discoveries'] if p['name']=='乌海葡萄'},{'葡萄'})
        self.assertEqual(sum(x['candidates'] for x in c['coverage']),len(c['discoveries']))
    def test_identity_and_deferred_details(self):
        from local_merge import D,stamp,clean
        from local_varieties import spelling
        self.assertEqual(spelling('日南一号'),spelling('日南１号'))
        self.assertNotEqual(spelling('日南11号'),spelling('日南1号'))
        c=dict(discoveries=[],pages=[],coverage=[],products=[],counts={},discovery={})
        def row(name,fields,**kwargs):
            return dict(goods='橘子',name=name,title='测试资料',url=URL,scope='品种记录',facts=fields,**kwargs)
        uid='lead-'+stamp([D[INDEX['橘子']]['path'],clean('宫川')])
        facts=[row('宫川',{'taste':'细嫩'},id=uid),row('宫川',{'appearance':'橙红色'}),
               row('蜜橘产区',{'sugar':'可溶性固形物12%'},registered='宫川早生、早选一号、其他原料')]
        def record(n):return dict(goods='橘子',parent='蜜橘产区',name=n,scope='宫川早生、早选一号',title='登记资料',url=URL)
        pack=dict(registered=[record('宫川早生'),record('早选一号')],before={},reviewed=[],
                  aliases=[dict(record('宫川'),alias='宫川早生')])
        delta=dict(facts=facts,stats={},feed=dict(register=[],prices=[]),varieties=pack)
        for _ in range(2):
            self.assertEqual(amend_projection(c,delta),[])
            ps={p['name']:p for p in c['discoveries']}
            self.assertEqual(len(c['discoveries']),3)
            self.assertEqual(ps['宫川']['layers']['taste']['value'],'细嫩')
            self.assertEqual(ps['宫川']['selection']['cultivarAliases'],['宫川早生'])
            self.assertNotIn('sugar',ps['宫川']['layers'])
            self.assertEqual(ps['早选一号']['lead']['dimensions'],0)
            self.assertEqual(len(ps['蜜橘产区']['lead']['varietyChildren']),2)
    def test_installed_board(self):
        from local_merge import UPDATE
        if not UPDATE.exists():self.skipTest('未安装公开增补')
        c=load(BASE)['catalogue']
        amend_projection(c,load(UPDATE))
        self.assertEqual(len({p['goods'] for p in c['discoveries'] if p['lead'].get('localFacts')}),327)
        self.assertTrue(all(x['candidates'] for x in c['coverage']))
        if c['discovery']['monitor'].get('recall'):
            from harvest_details import CORE
            byid={p['id']:p for p in c['discoveries']}
            for p in c['discoveries']:
                for key in CORE:
                    if key in p['layers']:
                        ev=p['evidence'][p['layers'][key]['index']]
                        self.assertFalse(ev['text'].startswith('品种名称 | '),p['name'])
                for r in p['lead'].get('registerLinks',[]):
                    if r['id']:self.assertEqual(byid[r['id']]['goods'],p['goods'])
        self.assertIn('长茎葡萄蕨藻',{p['name'] for p in c['discoveries'] if p['goods']=='海葡萄'})
