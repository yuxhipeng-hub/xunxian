"""Offline regressions. These make no web requests and do not use previous prototype data."""
from datetime import date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import json

import run
from extract import signals, page_info
from sources import COLUMNS, FEEDS, WATCH, parse, read_column, supported, download, pass_title

F=FEEDS[0]
ST=date(2026,12,17)
URL='https://www.ganzhou.gov.cn/gzszf/c100022/202612/'+'a'*32+'.shtml'
SECOND=URL.replace('a'*32,'b'*32)
TITLE='果园迎来新丰收'
def article(pub='2026-12-17',meta='2026-12-17',body='近日，信丰县一家合作社的脐橙进入采收旺季，果农正在分选准备发货。',t=TITLE):
    return (f'<html><head><meta name="PubDate" content="{meta}"></head><body>'
            f'<h1 class="article-title">{t}</h1><publishtime>{pub}</publishtime>'
            f'<ucapcontent><p>{body}</p></ucapcontent></body></html>').encode()
def links(urls):
    return ''.join(f'<h4><a href="{u}">{TITLE}</a><span>2026-12-17</span></h4>' for u in urls).encode()

def sample(raw=None,watch=False,prior=None):
    def get(url):
        if url==F.url:return links([URL,SECOND,URL])
        if url in (URL,SECOND):return article() if raw is None else raw
        raise TimeoutError('offline')
    return run.run(reader=get,delay=0,progress=lambda s:None,today=ST,previous=prior,watch=watch)

class Safety(unittest.TestCase):
    def test_registration(self):
        self.assertTrue(supported(URL))
        for u in ['http://www.ganzhou.gov.cn/',URL+'?p=2',URL.replace('gov.cn','gov.cn.example.com'),
                  'https://127.0.0.1/test','file:///tmp/123','https://other.gov.cn/']:
            with self.assertRaises(ValueError):download(u)
    def test_index_dedup_and_boundaries(self):
        docs=read_column(F,F.url,links([URL,URL,'//www.invalid.com/x',SECOND]))
        self.assertEqual(len(docs),2)
        self.assertEqual(docs[0]['stamp'],ST.isoformat())
        self.assertEqual(docs[0]['via'],'宽搜')
        self.assertFalse(pass_title('寒潮影响油菜生长'))
    def test_future_bad_and_conflicting_dates(self):
        for raw in (article(meta='2025-01-03'),article(pub='2026-12-18',meta='2026-12-18'),article(pub='2026-02-30'),article(pub='')):
            with self.assertRaises(ValueError):page_info(raw,{'url':URL},ST)
    def test_bad_title(self):
        with self.assertRaisesRegex(ValueError,'标题'):
            page_info(article(),{'url':URL,'title':'新城开发区招商会'},ST)
    def test_missing_body(self):
        with self.assertRaises(ValueError):
            page_info(article(body=''),{'url':URL},ST)

class Datapath(unittest.TestCase):
    def test_reference_cannot_turn_into_discovery(self):
        with patch.dict(WATCH,{URL:'重合',SECOND:'重合2'},clear=True):
            a=sample(watch=True)
        self.assertEqual(a['stats']['refhit'],2)
        self.assertEqual(a['stats']['extra'],0)
        self.assertEqual(a['stats']['unique'],1)
        self.assertEqual(a['stats']['duplicates'],1)
        self.assertTrue(all(i['page']==F.url for i in a['items']))
    def test_all_offline(self):
        a=sample()
        def bad(url):raise TimeoutError()
        b=run.run(reader=bad,delay=0,progress=lambda x:None,today=ST,previous=a)
        self.assertEqual((b['stats']['goodpages'],b['stats']['unique'],b['stats']['extra']),(0,0,0))
        self.assertEqual(len(b['pages']),len(COLUMNS))
        self.assertTrue(all(i['status']=='error' for i in b['items']))
        self.assertNotIn('脐橙进入采收旺季',run.render(b))
    def test_replay_and_change(self):
        a=sample()
        b=sample(prior=a)
        self.assertEqual(b['new'],[])
        c=sample(raw=article(body='今日天气晴朗，果农们的脐橙进入采收旺季，合作社正在加快分选发货。'),prior=a)
        self.assertTrue(c['items'][0]['changed'])
    def test_literal_locator(self):
        doc=sample()['items'][0]
        meta,ps=page_info(article(),{'url':URL},ST)
        self.assertIn(doc['excerpt'],ps[doc['paragraph']-1])
        self.assertIn(doc['clue'],doc['excerpt'])
        self.assertTrue(all(v['term'] in ps[v['paragraph']-1] for v in doc['terms']))
        self.assertNotIn('inventory',doc)
    def test_unsuitable(self):
        self.assertIsNone(signals('苹果糖上新',['水果门店苹果糖上市季，快来打卡。'])[0])
        self.assertIsNone(signals('越南火龙果进口',['火龙果上市季本周首次抵达口岸。'])[0])
        self.assertIsNone(signals('草莓迎新季',['当地草莓预计进入采收旺季。'])[0])
    def test_supply_and_risk(self):
        f,reason=signals('本地脐橙助农促销',['龙南有一户果农说，果子还没摘，大半已被客商订走。'])
        self.assertIsNone(f)
        self.assertEqual(reason,'正文缺少水果品名')
        f,_=signals('本地脐橙助农促销',['龙南有一户果农说，脐橙还没摘，大半已被客商订走。'])
        self.assertEqual(f['kind'],'产销动态')
        f,_=signals('柑橘寒冻风险',['预计下周局地柑橘会出现寒冻害，请及时做好防寒。'])
        self.assertEqual(f['kind'],'天气与物候')
    def test_entities_need_literal_evidence(self):
        paras=['桃溪镇悠然家庭农场的草莓迎来头茬采摘期。']
        s,_=signals('草莓抢鲜上市',paras)
        self.assertEqual(s['prospects'],[{'name':'桃溪镇悠然家庭农场','paragraph':1}])
    def test_escape(self):
        d=sample()
        d['items'][0]['title']='</script><img src="bad">'
        rendered=run.render(d)
        self.assertNotIn('</script><img',rendered)
        self.assertNotIn('/*PAYLOAD*/null',rendered)
    def test_offline_keeps_previous_page_separate(self):
        good=sample()
        def fail(u):raise OSError()
        bad=run.run(reader=fail,delay=0,progress=lambda x:None,today=ST,previous=good)
        with tempfile.TemporaryDirectory() as t,patch.multiple(run,ROOT=Path(t),JSON=Path(t)/'demo.json',REPORT=Path(t)/'demo.html'):
            run.publish(good)
            run.publish(bad)
            self.assertTrue((Path(t)/'上轮快照.html').exists())
            self.assertNotIn('脐橙进入采收旺季',run.REPORT.read_text(encoding='utf-8'))
            self.assertIn('脐橙进入采收旺季',(Path(t)/'上轮快照.html').read_text(encoding='utf-8'))
            self.assertEqual(json.loads(run.JSON.read_text(encoding='utf8'))['stats']['goodpages'],0)

if __name__=='__main__':unittest.main()
