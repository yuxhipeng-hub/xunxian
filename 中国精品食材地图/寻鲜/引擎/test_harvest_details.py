"""No external calls. Check provenance, exact unit preservation and narrowing."""
from datetime import date
from types import SimpleNamespace
from unittest import TestCase
from harvest_bind import INDEX
from harvest_publish import convert
from harvest_details import enrich, read_page, product_table, add_fact, when, details
from harvest_target import plan, verify, excerpts

def doc(t,title='梨的介绍'):
    return dict(title=title,url='https://fruit.example.org/cultivar',date='2026-11-11',
                text=t,site='果树所',kind='搜索正文')

def lead(n='甲梨'):
    e=doc(n)
    r=dict(fields={},name=n,cycle='本轮',mode='名单',channel='新品',latest=False,
           evidence=dict(source=e['site'],title=e['title'],date=e['date'],url=e['url'],text=n,paragraph=1))
    return convert(INDEX['梨'],n,[r],SimpleNamespace(tag='test'))

def run(t,*names):
    c=dict(discoveries=[lead(n) for n in names],discovery={})
    enrich(c,[dict(ids=[INDEX['梨']],docs=[doc(t)])])
    return {p['name']:p for p in c['discoveries']}

class Profiles(TestCase):
    def test_multiple_sources(self):
        p=lead()
        c={'discovery':{},'discoveries':[p]}
        d=doc('甲梨果肉细嫩，脆甜多汁。')
        enrich(c,[dict(ids=[INDEX['梨']],docs=[d,dict(d,url=d['url']+'2',text='甲梨在7月中下旬成熟。')])])
        self.assertIn('细嫩',p['layers']['taste']['value'])
        self.assertEqual(p['referenceMonths'],[7])
        self.assertNotEqual(p['layers']['taste']['index'],p['layers']['season']['index'])
        self.assertFalse(p['quality']['textures'])
        self.assertEqual(c['discovery']['details'],1)
        self.assertEqual(c['discovery']['rich'],0)
    def test_lost_context(self):
        t='【目的】比较甲梨、乙梨两种滇红梨。研究方法略。'+'文字'*150+'【结论】比较发现甲梨口感略酸，乙梨的甜度最高。'
        for p in run(t,'甲梨','乙梨').values():
            self.assertIn('comparison',p['layers'])
            self.assertNotIn('taste',p['layers'])
            self.assertNotIn('sugar',p['layers'])
    def test_multi_subject(self):
        items=run('甲梨在7月采收，乙梨在8月成熟。乙梨单果重230克。','甲梨','乙梨')
        self.assertNotIn('season',items['甲梨']['layers'])
        self.assertNotIn('spec',items['甲梨']['layers'])
        self.assertIn('spec',items['乙梨']['layers'])
        self.assertNotIn('origin',details('甲梨新品种展会在浙江举办。','甲梨'))
        self.assertNotIn('sugar',details('甲梨含糖量比普通梨高出20%。','甲梨'))
    def test_no_header_leak(self):
        items=run('甲梨\n乙梨\n果肉细嫩，香甜多汁。','甲梨','乙梨')
        self.assertNotIn('taste',items['甲梨']['layers'])
        self.assertIn('taste',items['乙梨']['layers'])
    def test_card_vs_group(self):
        t='产品名称 | 青山红梨 | 产品类别 | 梨\n品种名称 | 甲梨、乙梨 | 收获时间 | 8月-10月\n主要产地 | 四川省青山县红梨镇 | 规格 | 200克\n产品外在特征 | 果肉细腻、清甜多汁。'
        values=list(product_table(doc(t)))
        self.assertTrue(values)
        self.assertEqual({x[0] for x in values},{'青山红梨'})
        self.assertFalse(list(product_table(doc(t+'\n产品名称 | 南山红梨'))))
    def test_short_name(self):
        items=run('长甲梨果肉白色，味道甘甜。','甲梨','长甲梨')
        self.assertIn('taste',items['长甲梨']['layers'])
        self.assertNotIn('taste',items['甲梨']['layers'])
    def test_plans(self):
        p=lead()
        first=plan([p])
        self.assertEqual(len(first),2)
        self.assertTrue(all('"甲梨" 梨' in x['query'] and x['uid']==p['id'] for x in first))
        prev=[j['query'] for j in first]
        again=plan([p],prev)
        self.assertTrue(again)
        self.assertFalse(any(j['query'] in prev for j in again))
    def test_verify(self):
        def field(k,v,t):return verify(lead(),k,v,(doc(t),1,t),['甲梨','乙梨'])
        self.assertFalse(field('sugar','含糖量15%','甲梨含糖量13%。'))
        self.assertFalse(field('sugar','含糖量13%','甲梨在7月上市，乙梨含糖量13%。'))
        self.assertFalse(field('season','4月','甲梨在4月开花。'))
        self.assertFalse(field('origin','青山县','甲梨在青山县举办种植观摩会。'))
        self.assertFalse(field('season','持续到次年3月','甲梨上市持续到次年3月。'))
        self.assertEqual(field('season','7月中下旬成熟','甲梨7月中下旬成熟。')[0],'7月中下旬')
        self.assertEqual(field('sugar','含糖量13%','甲梨含糖量13%。')[0],'含糖量13%')
        self.assertEqual(field('production','在青山县试种','甲梨在青山县试种。')[0],'在青山县试种')
        self.assertFalse(field('taste','口感偏甜','苹果口感偏甜。'))
    def test_no_offtopic(self):
        self.assertFalse(excerpts(lead(),[{'uid':lead()['id'],'docs':[doc('介绍乙梨的果香和口感。')]}]))
    def test_added_field_needs_quote(self):
        p=lead()
        add_fact(p,'sugar','最高22度',p['evidence'][0],100)
        self.assertNotIn('sugar',p['layers'])


    def test_single_supplement_without_external_calls(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from test_workbench_search import Fixture
        from harvest_target import single
        with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            f=Fixture(folder)
            s=f.manager
            s.config['profiles'][0]['model']='deepseek-flash'
            p=lead()
            base=dict(started='2026-12-17T14:00:00+08:00',discovery={'tag':'test'},pages=[],terms=[],counts={},discoveries=[p])
            s.history=[{'catalogue':base}]
            calls=[]
            def simulated(profile,path,body,timeout):
                calls.append(path)
                if path=='/tools/search':
                    return {'results':[dict(url='https://fruit.example.org/news',title='甲梨选育',
                            content='甲梨为新育成的梨品种，果肉脆嫩多汁，单果重180克。')]}
                self.assertEqual(path,'/chat/completions')
                rows=[[1,1,'taste','果肉脆嫩多汁'],[1,1,'spec','单果重180克'],[1,1,'sugar','糖度21%']]
                return dict(choices=[dict(message=dict(content=json.dumps(dict(rows=rows))))])
            s.transport=simulated
            with patch('harvest_target.balance',return_value={'CNY':1}),patch('harvest.balance',return_value={'CNY':1}),patch('harvest_target.OUT',Path(folder)),patch('harvest.OUT',Path(folder)):
                result=single(s,p['id'],lambda _:None)['catalogue']
            self.assertEqual(len(calls),3)
            self.assertEqual(result['discoveries'][0]['lead']['dimensions'],2)
            self.assertEqual(set(p['layers']),{'variety'})
            self.assertEqual(result['discovery']['detailRuns'][0]['after'],1)
            self.assertNotIn('sugar',result['discoveries'][0]['layers'])

