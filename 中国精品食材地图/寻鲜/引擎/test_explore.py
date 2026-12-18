"""Offline regression tests for the independent DeepSeek path."""
from datetime import date
from unittest import TestCase
from unittest.mock import patch
import json
from deepseek_api import ApiError,DeepSeek,NoRedirect,load_key
import explore as m

DAY=date(2026,12,17)
BASE='浙江省嘉兴市秀洲区油车港镇青禾草莓园的红颜草莓已开始采收，棚内的工人正在分拣。'
TASTE='基地依山而建，这里的红颜草莓酸甜适口，果肉细腻。外地礼盒另行寄送。'
PRED=dict(id=1,owner='青禾草莓园',product='红颜草莓',district='秀洲区',town='油车港镇',village='',base=3,quality=4,harvest=3)
DOC=dict(id=1,url='https://fruit.example.org/one',title='青禾草莓园迎来采摘季',phase='发现',
         stamp='2026-12-15T16:00:00+00:00',published='2026-12-16',authority=3,dateOk=True,titleOk=True,status='已读正文')


def row(pred=None,doc=None,parts=None):
    return m.verify({**PRED,**(pred or {})},{**DOC,**(doc or {})},parts or {3:BASE,4:TASTE},DAY)


class DemoAPI:
    model='offline-test'
    calls=[]
    def __init__(self):
        self.words=[]
        self.requests=[]

    def ask(self,prompt,data,tokens=0):
        if prompt==m.PLAN:
            return {'queries':['农场 近期 草莓', 'https://invalid.example.org']}
        if prompt==m.PICK:
            return {'ids':[1,1,999]}
        return {'rows':[PRED,dict(PRED,id=999),dict(PRED,owner='编造主体')]}

    def search(self,q):
        self.words.append(q)
        hit=dict(DOC,date=DOC['stamp'])
        return [hit,hit,dict(hit,url='file:///tmp/fake')]

    def fetch(self,url):
        self.requests.append(url)
        graded=BASE+'本园经无损检测逐果分选，特级果糖度达到14°Bx，单果重不低于30克。'
        return dict(title=DOC['title'],content='\n'.join([DOC['title'],'发布日期 2026-12-16',graded,TASTE*3]))


class ExploreTest(TestCase):
    def test_no_old_sources_or_guessed_links(self):
        demo=DemoAPI()
        report=m.research(demo,'当季水果',DAY,progress=lambda _:None)
        self.assertEqual(len(demo.words),2)
        self.assertIn('青禾草莓园',demo.words[1])
        self.assertEqual(demo.requests,[DOC['url']])
        self.assertEqual(report['stats']['ask'],1)
        self.assertEqual(len(report['rejected']),1)
        self.assertNotIn('_body',json.dumps(report))
        self.assertEqual(len(report['docs']),1)

    def test_only_local_key(self):
        with patch.dict('os.environ',{'DEEPSEEK_API_KEY':'test-value'}):
            self.assertEqual(load_key(),'test-value')
        with self.assertRaises(ApiError):
            DeepSeek('')
        self.assertIsNone(NoRedirect().redirect_request(None,None))

    def test_secret_not_a_query(self):
        with self.assertRaises(ApiError):
            m.research(DemoAPI(),'sk-'+'x'*23,DAY)
        with self.assertRaises(ApiError):
            m.research(DemoAPI(),'https://news.example.org',DAY)

    def test_non_web_url(self):
        for s in ['file:///local','https://127.0.0.1/x','https://name:secret@domain.org/x','javascript:void(0)','http://localhost/x','https://host.lan/']:
            self.assertFalse(m.url_ok(s))
        self.assertTrue(m.url_ok(DOC['url']))

    def test_fabricated_actor_and_fruit(self):
        for k in ['owner','product']:
            with self.assertRaises(ValueError):
                row({k:'原文无此内容'})
        with self.assertRaises(ValueError):
            row(dict(product='红颜草莓、白草莓'))

    def test_no_adjacent_claim_theft(self):
        self.assertFalse(row(parts={3:BASE,4:'隔壁的红颜草莓酸甜适口。'})['quality'])
        self.assertFalse(row(parts={3:BASE,4:'隔壁的绿山果园出产的红颜草莓清甜。'})['quality'])
        self.assertTrue(row()['quality'])
        self.assertEqual(row(dict(harvest=0,quality=0))['stage'],'先问样')

    def test_date_and_source_check(self):
        for patchdoc in [dict(published='2026-11-10'),dict(dateOk=False),dict(titleOk=False),
                         dict(authority=2),dict(status='仅搜索正文')]:
            self.assertEqual(row(doc=patchdoc)['stage'],'待补证')
        self.assertEqual(row(parts={3:BASE+'果园已全部售完。',4:TASTE})['stage'],'暂缓')
        self.assertFalse(row(parts={3:BASE.replace('已开始','预计下周'),4:TASTE})['harvest'])

    def test_unsupported_location(self):
        self.assertEqual(row(dict(town='不存在的镇'))['stage'],'待补证')
        self.assertEqual(row(dict(village='捏造的村'))['village'],'')
        self.assertFalse(row(dict(owner=''))['stage']=='先问样')

    def test_explicit_short_name_not_a_town_guess(self):
        short=row(parts={3:BASE.replace('秀洲区','秀洲'),4:TASTE})
        self.assertEqual(short['district'],'秀洲区')
        self.assertIn('简称',short['geo']['status'])
        absent=row(parts={3:BASE.replace('秀洲区',''),4:TASTE})
        self.assertFalse(absent['geo']['ok'])

    def test_adjacent_taste_needs_direct_evidence(self):
        a=row(dict(quality=0),parts={3:BASE,4:'摘下一颗红颜草莓放入口中，酸甜适口。'})
        b=row(dict(quality=0),parts={3:BASE,4:'另一家农场摘下一颗红颜草莓放入口中，酸甜适口。'})
        self.assertTrue(a['quality'])
        self.assertFalse(b['quality'])

    def test_explicit_date_disagreement(self):
        doc=DOC.copy()
        m.parse_page(dict(title=DOC['title'],content='发布于 2026年12月14日\n'+BASE+TASTE*4),doc,DAY)
        self.assertFalse(doc['dateOk'])

    def test_browser_escape(self):
        report=m.research(DemoAPI(),'</script><img src=x>',DAY,progress=lambda _:None)
        self.assertNotIn('</script><img src=x>',m.render(report))

    def test_private_result_cannot_be_published(self):
        report=m.research(DemoAPI(),'时令水果',DAY,progress=lambda _:None)
        with patch.object(m.tempfile,'NamedTemporaryFile') as writer:
            for marker in ({'privateNote':'内部备注'},{'services':{}}):
                with self.assertRaises(ApiError):
                    m.publish(report | marker)
            writer.assert_not_called()

    def test_limit(self):
        api=DeepSeek('sk-'+'x'*24)
        api.calls=[{'kind':'fetch'}]*18
        with self.assertRaises(ApiError):
            api.fetch(DOC['url'])
