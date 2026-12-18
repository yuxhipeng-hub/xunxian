"""Directory lookups must use exactly the paths shown in the confirmation dialog."""
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from catalog_scan import DIRECTORY
from harvest import Pass
from harvest_bind import INDEX
from harvest_details import summarize
from harvest_extract import extract
from harvest_follow import follow
from harvest_publish import finish
from new_arrivals import next_partitions,refresh
from providers import ApiError
from settings import directory_ids
from test_harvest_details import lead
from vault import Vault
from workbench_search import Focus


class OfflineGateway:
    model='mock'
    blocked=False
    bindings={'chat':{'kind':'mock'}}
    limits={}
    _keys=()
    def __init__(self):
        self.terms=[]
    def guard(self,text):
        pass
    def search(self,term):
        self.terms.append(term)
        return [dict(url='https://example.org/peach',date='2026-12-16',title='桃品种果园试验',
              content='果树研究所对两个桃品种进行了对照试验。秋测试桃在浙江省杭州市试种，口感清甜，九月成熟。中油测试油桃在当地开展试种，果肉爽脆。')]
    def ask(self,prompt,source,tokens):
        if '网页' in source:
            return dict(rows=[[1,'秋测试桃','浙江省杭州市','清甜','九月','试种'],[1,'中油测试油桃']])
        return dict(rows=[])


class DirectoryLookups(TestCase):
    def test_all_prefixes(self):
        prefixes={tuple(r['path'][:n]) for r in DIRECTORY for n in range(4)}
        self.assertEqual([sum(len(p)==n for p in prefixes) for n in range(4)],[1,12,71,327])
        for prefix in prefixes:
            path=list(prefix)
            request=dict(schema='xunxian-request-1',section='pick',month=12,year='2026',path=path,
                         query=path[-1] if path else '全部食材')
            scope=Focus(request,[],date(2026,12,18)).scope
            ids=[i for i,r in enumerate(DIRECTORY) if r['path'][:len(path)]==path]
            self.assertEqual(directory_ids(scope['path'],dict(partitionIds=ids)),ids)
            self.assertEqual(next_partitions(path,{}),ids[:8])
            with self.assertRaises(ApiError):
                directory_ids(path,dict(partitionIds=ids[:-1]))

    def test_changed_rotation_stops_before_request(self):
        s=SimpleNamespace(history=[dict(catalogue=dict(discovery=dict(arrivalVisits={'0':1})))])
        api=OfflineGateway()
        with self.assertRaises(ApiError):
            refresh(s,api,['水果'],lambda _:None,expected=list(range(8)))
        self.assertEqual(api.terms,[])

    def test_one_leaf_retains_other_evidence(self):
        pear=lead('秋测试梨')
        pear['lead'].update(archive=True,updated=True)
        queue=dict(goods='梨',name='存疑梨')
        catalogue=dict(discoveries=[pear],discovery=dict(monitor=dict(cards=1)),localFeed=dict(news=[]),
            started='2026-12-01T00:00:00',pages=[],terms=[],counts={},reviewQueue=[queue],
            coverage=[dict(path=d['path'],id='',fields=[]) for d in DIRECTORY])
        summarize(catalogue)
        history=[dict(catalogue=catalogue,scope={},stats={})]
        api=OfflineGateway()
        i=INDEX['桃']
        with TemporaryDirectory() as tmp, patch('harvest.OUT',Path(tmp)),patch('harvest_publish.OUT',Path(tmp)),\
             patch('harvest_target.OUT',Path(tmp)),patch('harvest.now',return_value='2026-12-18T01:11:04+08:00'):
            s=SimpleNamespace(history=history,config={'revision':1},vault=Vault(tmp))
            job=Pass.start(s,[i],api,lambda _:None)
            job.save(scope=DIRECTORY[i]['path'])
            job.acquire()
            extract(job)
            follow(job)
            result=finish(job,with_details=True)
        out=result['catalogue']
        self.assertEqual(result['scope']['path'],DIRECTORY[i]['path'])
        self.assertEqual(out['discovery']['scanned'],1)
        self.assertEqual(out['discovery']['monitor'],catalogue['discovery']['monitor'])
        self.assertEqual(out['localFeed'],catalogue['localFeed'])
        self.assertIn(queue,out['reviewQueue'])
        self.assertEqual([p for p in out['discoveries'] if p['goods']!='桃'],[pear])
        self.assertTrue(any(p['name']=='秋测试桃' for p in out['discoveries']))
        self.assertTrue(any(r['name']=='中油测试油桃' for r in out['reviewQueue']))
        self.assertTrue(api.terms and all('桃' in term and '油桃' not in term for term in api.terms))
