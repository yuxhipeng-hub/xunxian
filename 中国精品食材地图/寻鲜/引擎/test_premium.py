"""Synthetic source and model responses. No internet, vault or credentials."""
from copy import deepcopy
from datetime import timedelta
import json
from unittest import TestCase

from buyer_data import payload
import explore
import premium
from providers import ApiError
from selection import unify
from sources import pass_title
from test_explore import DemoAPI, BASE, DOC, TASTE
from test_selection import TODAY, farm, story

RULE='评委从可溶性固形物、口感风味、单果重和果形等多项指标打分。'
WIN='最终，31号嘉定镇龙虎村青禾果园，以93.14分的成绩荣获今年“脐橙王”桂冠。'
GRADE='该园经无损检测逐果分选，特级果糖度达到14°Bx，单果重不低于30克。'

def columns(item):
    return dict(items=[item],targets=unify([item],TODAY),generated=str(TODAY),referenceDate=str(TODAY))

def competition(line=WIN,back=0):
    return columns(story('信丰县脐橙王诞生',['江西省信丰县举行了脐橙果品质量评比。',RULE,line],back=back))
def report(api):
    return explore.research(api,'本月高端水果',TODAY,lambda s:None)

class AdmissionTests(TestCase):
    def test_scope(self):
        for value in ('沙糖桔','砂糖桔','沙糖橘','金秋砂糖橘','砂 糖 橘','统货','处理果'):
            self.assertTrue(premium.excluded(value))
            self.assertFalse(premium.scope_query(value+' 果王',0))
            self.assertFalse(pass_title(value+' 果品品质评比'))
        for value in ('脐橙','草莓','冰糖橙','春红糖橘'):
            self.assertFalse(premium.excluded(value))
        with self.assertRaisesRegex(ApiError,'已排除'):
            explore.research(DemoAPI(),'只找砂糖橘',TODAY,lambda s:None)

    def test_snapshot_plain_sweetness_is_not_a_grade(self):
        data=columns(farm())
        self.assertEqual(data['targets'][0]['rank'],1)
        x=premium.screen(data)
        self.assertFalse(x['products'])
        self.assertFalse(x['targets'])
        self.assertEqual(x['screening']['excluded'],{premium.WEAK:1})

    def test_winning_orchard_with_rubric(self):
        d=competition()
        p=premium.screen(d)
        self.assertEqual(p['products'][0]['premium']['kind'],'评比获奖')
        self.assertEqual(p['products'][0]['owner'],'青禾果园')
        self.assertIn('龙虎村',p['products'][0]['address'])
        self.assertNotIn('brix',p['products'][0]['quality'])
        self.assertNotIn('market',p['products'][0])
        self.assertEqual(p,premium.screen(p))
        self.assertEqual(payload(p,today=TODAY)['products'],p['products'])
        self.assertFalse(payload(p,today=TODAY+timedelta(days=31))['products'])

    def test_award_cannot_borrow_criteria_or_assume_stock(self):
        for change in ('other','undated','sold','wrong','place','campaign'):
            d=competition()
            row=d['targets'][0]
            if change=='other': row['proofs'][-1]['source']='elsewhere'
            if change=='undated': d['items'][0]['published']=''
            if change=='sold': row['stage']='暂缓'
            if change=='wrong': row['product']='苹果'
            if change=='place': row['geo']['ok']=False
            if change=='campaign': row['proofs'][-1]['text']='单果重、可溶性固形物等是我们的宣传用语。'
            self.assertFalse(premium.screen(d)['targets'],change)

    def test_no_award_by_marketing_or_other_orchard(self):
        for line in (WIN.replace('荣获','未能荣获'),WIN.replace('今年','去年'),
                     WIN.replace('荣获','角逐'),WIN.replace('93.14分','超高人气'),
                     WIN.replace('以93','另一家果园以93')):
            self.assertFalse(premium.winning(line,'青禾果园','脐橙'))

    def test_real_sorting_needs_both_specs_and_harvest(self):
        whole='近日，秀洲区油车港镇青禾草莓园的头茬红颜草莓已成熟，入口脆甜。'+GRADE
        good=columns(farm(whole))
        self.assertEqual(premium.screen(good)['targets'][0]['premium']['kind'],'果园分级')
        for line in (whole.replace('14°Bx','很高'),whole.replace('特级果','草莓'),whole.replace('30克','很大'),
                     whole.replace('无损检测逐果','人工'),whole.replace('青禾','隔壁青禾'),
                     whole.replace('特级果','砂糖桔特级果'),whole+'本园已售罄。'):
            self.assertFalse(premium.screen(columns(farm(line)))['targets'],line)
        self.assertFalse(premium.screen(good,TODAY+timedelta(days=15))['targets'])

    def test_web_weak_will_not_get_extra_queries(self):
        class Weak(DemoAPI):
            def fetch(self,url):
                return dict(title=DOC['title'],content='\n'.join([DOC['title'],'发布日期 2026-12-16',BASE,TASTE*3]))
        api=Weak()
        result=report(api)
        self.assertEqual(len(api.words),1)
        self.assertIn('口感',api.words[0])
        self.assertNotIn('评比',api.words[0])
        self.assertFalse(result['targets'])
        self.assertEqual(result['stats']['ask'],0)
        self.assertIn(premium.WEAK,result['screening']['excluded'])
        self.assertEqual(result,premium.screen(result))

    def test_web_award_requires_verified_article(self):
        class Competition(DemoAPI):
            def fetch(self,url):
                line='浙江省嘉兴市秀洲区油车港镇青禾草莓园的红颜草莓已开始采收，以93.14分荣获金奖。'
                return dict(title=DOC['title'],content='\n'.join([DOC['title'],'发布日期 2026-12-16',line,RULE,TASTE]))
        result=report(Competition())
        self.assertEqual(result['products'][0]['premium']['kind'],'评比获奖')
        for key,value in (('titleOk',False),('dateOk',False),('status','仅搜索正文'),('authority',1)):
            copy=deepcopy(result)
            copy['docs'][0][key]=value
            self.assertFalse(premium.screen(copy)['products'])

    def test_prevent_banned_calls(self):
        class Mixed(DemoAPI):
            def ask(self,prompt,data,tokens=0):
                if prompt==explore.PLAN:return {'queries':['砂糖橘 农场 丰收','脐橙 金奖 果园']}
                return super().ask(prompt,data,tokens)
            def search(self,q):
                self.words.append(q)
                return [dict(DOC,title='沙糖桔喜获金奖')]
        api=Mixed()
        result=report(api)
        self.assertEqual(len(api.words),1)
        self.assertNotIn('砂糖橘',api.words[0])
        self.assertFalse(api.requests)
        self.assertEqual(result['docs'][0]['status'],'采购范围外')

    def test_no_backfill_on_model_abstention(self):
        class Abstain(DemoAPI):
            def ask(self,prompt,data,tokens=0):
                if prompt==explore.PICK:return {'ids':[]}
                return super().ask(prompt,data,tokens)
        api=Abstain()
        self.assertFalse(report(api)['products'])
        self.assertFalse(api.requests)

    def test_ui_isolated_from_private_and_raw_data(self):
        saved=report(DemoAPI())
        saved.update(privateNote='内部最高采购价',services={'chat':'内部连接名称'})
        p=payload(competition(),saved,TODAY)
        self.assertEqual(len(p['products']),2)
        self.assertFalse(p['demo'])
        text=json.dumps(p,ensure_ascii=False)
        for private in ('内部最高采购价','内部连接名称','"queries"','"task"','"items"'):
            self.assertNotIn(private,text)
        saved['docs'][0]['status']='仅搜索正文'
        self.assertFalse(payload(None,saved,TODAY)['products'])
