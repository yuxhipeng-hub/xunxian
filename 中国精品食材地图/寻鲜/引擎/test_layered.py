"""No API or permanent user data access."""
from datetime import date
from unittest import TestCase
from catalog_scan import plan, DIRECTORY
from layer_evidence import choose, relevant
from layer_market import sources
from layer_project import period,project
from settings import Settings

DAY=date(2026,12,17)
def idx(name):return next(i for i,row in enumerate(DIRECTORY) if row['path'][2]==name)
def doc(text,title='苹果种植'):
    return dict(title=title,site='样例',url='https://example.org/apple',date='2026-12-10',
                kind='搜索正文',text=text,authority=3)

class LayerTests(TestCase):
    def test_exact_scopes(self):
        jobs=plan(DAY)
        base=[j for j in jobs if j['layer']=='基础']
        self.assertEqual(len(base),327)
        self.assertEqual([j['ids'] for j in base],[[i] for i in range(327)])
        self.assertEqual(len({j['query'] for j in base}),327)
        self.assertEqual(len([j for j in jobs if j['layer']=='行情']),71)
        self.assertEqual(len([j for j in jobs if j['layer']=='客群']),16)

    def test_reference_without_supplier(self):
        line='陕西苹果每年9月至11月集中上市，果肉香脆细腻。'
        i=idx('苹果')
        rows=choose(i,[dict(layer='基础',docs=[doc(line)])])
        p=project(i,rows,dict(base=1,origin=[1,'陕西','伪造城市'],variety=[1,'伪造品种'],taste=[1,'香脆细腻'],season=[1,'上市','9月至11月']),None,[])
        self.assertEqual(p['origin'],'陕西')
        self.assertFalse(p['varieties'])
        self.assertEqual(p['referenceMonths'],[9,10,11])
        self.assertFalse(p['owner'])
        for k in ('peak','supply','harvest','metrics'):self.assertNotIn(k,p['selection'])
        self.assertNotIn('cost',p)
        self.assertEqual(len(p['evidence']),1)
        self.assertIsNone(project(i,[],dict(base=1),None,[]))
        self.assertFalse(relevant(i,'新品苹果手机'))
        self.assertFalse(relevant(idx('菠萝'),'菠萝蜜的产地和口感'))
        self.assertFalse(relevant(idx('龙虾'),'湖北小龙虾的养殖技术'))

    def test_separate_calendar_ranges(self):
        self.assertEqual(period('3月-4月、9月-11月'),[3,4,9,10,11])
        self.assertEqual(period('11月至次年3月'),[11,12,1,2,3])
        self.assertEqual(period('次年同期开始收获，可持续至10月份'),[])
        self.assertEqual(period('10月持续至年底'),[10,11,12])
        self.assertFalse(period('春季'))

    def test_prices_require_units_and_stable_market(self):
        title='2026年12月16日样例批发市场价格行情'
        d=doc('苹果 | 4.50\n数据来源：农业农村部信息中心',title)
        j=dict(layer='行情',docs=[d])
        self.assertFalse(sources([j],DAY)[0])
        d['text']+='\n单位：元/公斤'
        x=sources([j],DAY)[0][idx('苹果')]
        self.assertEqual(x['series'][0]['date'],'2026-12-16')
        self.assertEqual(x['series'][0]['price'],4.5)
        self.assertEqual(x['source'],'样例批发市场')
        d['text']='1 | 粮油 | 米 | 粳米（一级） | 元/斤 | 2.20\n批发价格'
        d['title']='铜仁市重点农产品批发市场主要粮油副食品批发价格（2026年12月16日）'
        self.assertEqual(sources([j],DAY)[0][idx('粳米')]['series'][0]['price'],4.4)

    def test_retains_only_latest_catalogue(self):
        s=object.__new__(Settings)
        first=dict(catalogue={'test':True},generated='00')
        s.history=[first]+[dict(generated=str(i))for i in range(10,25)]
        s.history=s.merged(dict(generated='26'))
        self.assertEqual(len(s.history),16)
        self.assertIn(first,s.history)
        self.assertNotIn(first,s.merged(dict(generated='27',catalogue={'test':True})))
