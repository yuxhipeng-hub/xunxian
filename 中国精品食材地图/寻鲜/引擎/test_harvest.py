"""Offline regression of the loss cases. Never talk to a provider."""
from unittest import TestCase
from datetime import date
from harvest import D,pick_jobs
from harvest_bind import route,invalid,source_section,raw_evidence,INDEX
from harvest_extract import table_rows,clean
from harvest_follow import lists
from layer_project import bound,period,project

class LossPrevention(TestCase):
    def test_all_scopes(self):
        ids=list(range(len(D)))
        plan=pick_jobs(ids,[],0,date(2026,12,17),{})
        self.assertEqual(len(ids),327)
        self.assertEqual({i for j in plan for i in j['ids']},set(ids))
        old=[j['query'] for j in plan]
        second=pick_jobs(ids,old,1,date(2026,12,17),{})
        self.assertEqual({i for j in second for i in j['ids']},set(ids))
        self.assertFalse(set(old)&{j['query'] for j in second})
    def test_short_table_and_headers(self):
        lines=['序号','品种名称','供种单位','---|---|---']
        for i in range(1,55):lines.extend([str(i),'瓜 '+str(i),'研究所'+str(i)])
        rows=list(table_rows('\n\n'.join(lines)))
        self.assertEqual(len(rows),54)
        self.assertEqual(rows[0]['org'],'研究所1')
        self.assertEqual(clean(rows[53]['name']),'瓜54')
        self.assertFalse(any(r['gap'] for r in rows))
        self.assertTrue(next(table_rows('序号\n品种名称\n选送单位\n2\n苏梦5号\n单位'))['gap'])
        self.assertEqual(list(table_rows('品种名称|品种甲|收获时间|七月\n主要产地|甲|产量|乙')),[])
        self.assertEqual(next(table_rows('序号|品种|育种单位\n1|W20|试验站'))['name'],'W20')
    def test_caption_and_word_boundaries(self):
        self.assertIn('佛见喜梨',[x for _,x,t in lists('玉露香梨、库尔勒香梨、佛见喜梨、红皮梨，','梨')])
        self.assertTrue(invalid(INDEX['梨'],'发病程度比苹果梨'))
        self.assertEqual(route(INDEX['桃'],'中油4号油桃'),INDEX['油桃'])
    def test_specific_month(self):
        self.assertEqual(period('九月上旬'),[9])
        self.assertEqual(period('6、7月份'),[6,7])
        self.assertEqual(period('十一月至次年二月'),[11,12,1,2])
        self.assertTrue(bound('建水酸石榴，上市日期为每年的九月上旬。','建水酸石榴','九月上旬',timed=True))
    def test_do_not_cross_subjects(self):
        self.assertFalse(bound('早酥梨7-8月采收，库尔勒香梨9-10月上市。','库尔勒香梨','7-8月',timed=True))
        self.assertFalse(bound('早熟李子在6月上旬上市，晚熟品种如秋姬李到9月成熟。','秋姬李','6月上旬',timed=True))
        self.assertFalse(bound('甲桃和乙桃分别于5月和8月上市。','甲桃','8月',timed=True))
        self.assertFalse(bound('甲桃，乙桃6月成熟。','甲桃','6月',timed=True))
        self.assertFalse(bound('甲桃在3月播种，7月成熟。','甲桃','3月',timed=True))
        self.assertTrue(bound('金光梨在8月到9月采摘，肉质细腻。','金光梨','8月到9月',timed=True))
    def test_cross_paragraph(self):
        def row(txt):
            return dict(direct=True,paragraph=1,text=txt,kinds=['base'],doc=dict(title='测试',url='https://example.org',site='test',date='',kind='搜索正文'))
        for group,name,other in [('葡萄','巨峰','户太八号'),('西瓜','麒麟无籽西瓜','寿光早春红玉'),('金桔','滑皮金桔','信丰金弹'),('蟠桃','秦蟠1号','中蟠102'),('石榴','建水酸石榴','会理石榴')]:
            x=project(INDEX[group],[row(name+'品种。'),row(other+'在8月至9月上市。')],dict(base=1,variety=[1,name],season=[2,'上市','8月至9月']),None,[])
            self.assertNotIn('season',x['layers'])
            self.assertFalse(x['referenceMonths'])
        x=project(INDEX['橘子'],[row('广西皇帝柑果皮较薄，橘子般清香爽甜。'),row('其他橘子品种。')],dict(base=2,variety=[1,'皇帝柑']),None,[])
        self.assertEqual(x['varieties'],['皇帝柑'])
    def test_literal_mention(self):
        src={'text':'美人酥、彩云红和满天红3个云南红梨品种。','title':'梨'}
        self.assertIsNone(source_section(src,raw_evidence(src),'满天星',[]))
        self.assertIsNotNone(source_section(src,raw_evidence(src),'满天红',[]))
