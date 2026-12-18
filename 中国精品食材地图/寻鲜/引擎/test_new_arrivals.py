"""Run without a configured account. Keep all test checkpoints in a disposable directory."""
from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import date
from types import SimpleNamespace
from vault import Vault
from new_arrivals import refresh, next_partitions, new_only, recent_docs, stamp, D, BATCH

class Offline:
    model='mock'
    blocked=False
    limits={}
    bindings={}
    def __init__(self):
        self.terms=[]
    def search(self,q):
        self.terms.append(q)
        if 'after:' not in q:return []
        return [dict(url='https://example.org/pears',date='2026-12-16',title='果树研究所梨新品种首次挂果',
              content='梨新品种“秋测试梨”在浙江省杭州市首次挂果，果肉清甜，口感爽脆。果农介绍该品种在九月成熟采摘。')]
    def ask(self,instruction,input,tokens):
        if '网页' in input:
            return dict(rows=[[1,'秋测试梨','浙江省杭州市','清甜','九月','首次挂果']])
        return dict(rows=[])

class NewProducts(TestCase):
    def test_current_market_matches_name_and_dates(self):
        from workbench_search import Focus
        path=next(x['path'] for x in D if x['path'][2]=='梨')
        p=dict(id='pear',name='佛见喜',owner='',selection=dict(path=path,cultivar='佛见喜',area={}))
        spec=dict(schema='xunxian-request-1',section='market',marketRefresh=True,year=2026,month=12,
                  productId='pear',query='佛见喜',path=path+['佛见喜'])
        obj=Focus(spec,[p],date(2026,12,17))
        doc=dict(status='已读正文',dateOk=True,titleOk=True,url='https://example.org/a',title='佛见喜市场评价')
        refs=[dict(id=1,paragraph=1)]
        for term,day in [('红梨','2026-12-16'),('佛见喜','2026-11-10'),('佛见喜','')]:
            obj.record([dict(doc,published=day)],{1:{1:term+'的批发报价与反馈'}},refs)
        self.assertEqual(obj.citations,[])
        obj.record([dict(doc,published='2026-12-15')],{1:{1:'佛见喜的批发报价与反馈'}},refs)
        self.assertEqual(obj.citations[0]['role'],'批发行情')
    def test_scopes(self):
        a=next_partitions([],{})
        b=next_partitions([],{'arrivalVisits':{str(i):1 for i in a}})
        self.assertEqual(len(b),BATCH)
        self.assertFalse(set(a)&set(b))
        self.assertEqual(next_partitions(D[a[0]]['path'],{}),a[:1])
    def test_recent(self):
        first=dict(title='新品种',date='2026-12-03',text='首次挂果')
        r=recent_docs(dict(docs=[first,first,dict(first,text='历史重复'),dict(first,text='普通消息',title='消息'),
                      dict(first,date='2026-03-01',text='旧材料'),dict(first,date='',text='无日期'),
                      dict(first,date='2027-01-01',text='时间错误')]),{stamp('历史重复')},date(2026,12,17))
        self.assertEqual(r['docs'],[first])
    def test_known(self):
        record=dict(latest=True,fields={'event':'首发'})
        found=list(new_only({(1,'早梨'):[record],(2,'早梨'):[record],(1,'晚梨'):[dict(record,latest=False)]},{(1,'早梨')}))
        self.assertEqual(found,[(2,'早梨',[record])])
    def test_round_trip(self):
        path=next(x['path'] for x in D if x['path'][2]=='梨')
        with TemporaryDirectory() as tmp, patch('harvest.OUT',Path(tmp)):
            user=SimpleNamespace(vault=Vault(tmp),config={'revision':1},
                history=[dict(catalogue=dict(discovery={'total':0},started='2026-12-01T00:00:00',pages=[],terms=[],
                          counts={},coverage=[dict(path=path)],discoveries=[]))])
            api=Offline()
            with patch('harvest.now',return_value='2026-12-17T10:12:13+08:00'):
                row=refresh(user,api,path,lambda x:None)
            self.assertEqual([p['name'] for p in row['catalogue']['discoveries']],['秋测试梨'])
            self.assertEqual(len(user.history[0]['catalogue']['discoveries']),0)
            self.assertIn('after:',api.terms[0])
            user.history=[row]
            api=Offline()
            with patch('harvest.now',return_value='2026-12-17T10:12:14+08:00'):
                r=refresh(user,api,path,lambda x:None)
            self.assertEqual(len(api.terms),1)
            self.assertEqual(r['catalogue']['discovery']['arrivalRuns'][-1]['found'],0)
