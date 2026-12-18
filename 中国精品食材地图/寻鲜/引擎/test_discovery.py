"""Offline non-award discovery tests, including fabricated and ambiguous associations."""
from copy import deepcopy
from datetime import timedelta
from unittest import TestCase

import discovery as scan
import explore
import premium
from test_explore import DAY, DOC, DemoAPI, PRED
from test_premium import columns, report
from test_selection import farm

PICK='秀洲区油车港镇青禾草莓园的“红颜”草莓近日已成熟，果农已经开始采收。'
BITE='记者摘下一颗“红颜”草莓试吃，甜中带酸，果肉软糯，香气浓郁。'
METHOD='基地实施疏花疏果，单株留果，严格控制单株负载。'
MEASURE='记者现场实测糖度达到14°Bx，果肉细腻多汁，香气清新。'
CULTIVAR='“云锦红”是省农业科学院联合选育的草莓新品种，果实渐变粉，甜酸适口、多汁，有哈密瓜风味。'
GROWER='秀洲区油车港镇青禾草莓园的“云锦红”草莓今年首次试种，现在已经可以采摘了，试种面积较小。'
def evidence(parts,kind='红颜'):
    return scan.traces(dict(enumerate(parts,1)),1,'青禾草莓园','草莓',kind,premium.excluded)

def result(parts,kind='红颜'):
    return premium.alternative('青禾草莓园','草莓',kind,evidence(parts,kind))

class SeedAPI(DemoAPI):
    def ask(self,prompt,data,tokens=0):
        if prompt==explore.PLAN:return {'queries':['草莓 农科院 选育']}
        if prompt==explore.PICK:return {'ids':[data['网页'][0][0]]}
        if data['文档'][0]['id']==1:return {'rows':[]}
        return {'rows':[dict(PRED,product='草莓',id=2,variety='云锦红',quality=0)]}
    def search(self,q):
        self.words.append(q)
        idx=len(self.words)
        return [dict(DOC,date=DOC['stamp'],url='https://agri.example.org/'+str(idx),
                     title='草莓新品种选育与主要性状' if idx==1 else '镇里草莓试种与采收现状')]
    def fetch(self,url):
        self.requests.append(url)
        one=url.endswith('/1')
        title='草莓新品种选育与主要性状' if one else '镇里草莓试种与采收现状'
        return dict(title=title,content='\n'.join([title,'发布日期 2026-12-16',CULTIVAR if one else GROWER,
                                              '这是当地农业技术服务部门发布的田间考察材料，资料记录种植户目前的情况，具体供应情况须向当地种植户核实。']))

class Diversified(TestCase):
    def test_queries_not_all_awards(self):
        pairs=scan.plan_terms(['草莓 获奖','脐橙 金奖','樱桃 评比','蓝莓 评委','苹果 果王'],premium.excluded)
        self.assertEqual(len(set(scan.route_for(q) for q,_ in pairs)),5)
        self.assertLessEqual(sum('奖' in q for q,_ in pairs),1)
        self.assertFalse(scan.plan_terms(['砂糖橘 果园'],premium.excluded))
    def test_alternating_articles(self):
        picks=list(scan.diversify([1,2,3,4,5],lambda n: n in (1,2,3)))
        self.assertEqual(picks,[1,4,2,5,3])
    def test_nonaward_positive(self):
        self.assertEqual(result([PICK,BITE,METHOD])[0],'田间试吃与栽培')
        self.assertEqual(result([GROWER,CULTIVAR],'云锦红')[0],'科研试种')
        self.assertEqual(result([PICK+MEASURE])[0],'产地实测与风味')
    def test_source_and_marketing_restrictions(self):
        for parts in ([PICK,BITE],[PICK,METHOD],[PICK,'老顾客说又香又甜，口碑很好。',METHOD],
                      [PICK,'隔壁的阳光果园开始采摘。',BITE,METHOD],
                      [PICK,BITE,'另一家农场采用疏花疏果。'],[PICK,BITE,'基地计划进行疏果。'],
                      [PICK,'这家合作社已经售罄。',BITE,METHOD],
                      [PICK,BITE.replace('红颜','白玉'),METHOD],
                      [PICK+MEASURE.replace('现场实测','预计')]):
            self.assertIsNone(result(parts),parts)
    def test_same_variety_only(self):
        for line in (CULTIVAR.replace('云锦红','玉白玉'),CULTIVAR.replace('农业科学院','经销商')):
            self.assertIsNone(result([GROWER,line],'云锦红'))
    def test_direct_measured_control(self):
        d=columns(farm(PICK+MEASURE))
        self.assertTrue(premium.screen(d)['products'])
        self.assertFalse(premium.screen(d,DAY+timedelta(days=15))['products'])
        d['targets'][0]['proofs'][-1]['source']='unrelated'
        self.assertFalse(premium.screen(d)['products'])
    def test_long_page_keeps_late_farm(self):
        page=dict(title=DOC['title'],content='\n'.join(['这是没有果园名称的当地发展背景。'*20]*13+[PICK,BITE,METHOD]))
        parts=explore.parse_page(page,dict(DOC),DAY)
        self.assertIn(14,parts)
        self.assertIn(16,parts)
        self.assertLessEqual(sum(map(len,parts.values())),2550)
    def test_cultivar_to_orchard(self):
        api=SeedAPI()
        rep=report(api)
        self.assertEqual(len(api.words),2)
        self.assertTrue(api.words[1].startswith('云锦红 草莓'))
        self.assertEqual(rep['products'][0]['premium']['kind'],'科研品种追查')
        self.assertEqual(rep['products'][0]['stage'],'小批核样')
        self.assertEqual(rep['products'][0]['varieties'],['云锦红'])
        self.assertNotIn('brix',rep['products'][0]['quality'])
        self.assertEqual(len({p['url'] for p in rep['products'][0]['evidence']}),2)
        for key,val in [('titleOk',False),('status','仅搜索正文'),('authority',1)]:
            broken=deepcopy(rep)
            broken['docs'][0][key]=val
            self.assertEqual(premium.screen(broken)['products'],[])
    def test_keep_lead_out_of_buy_list(self):
        d=columns(farm(PICK+BITE))
        out=premium.screen(d)
        self.assertFalse(out['products'])
        self.assertEqual(len(out['investigations']),1)
        self.assertEqual(premium.screen(out),out)
