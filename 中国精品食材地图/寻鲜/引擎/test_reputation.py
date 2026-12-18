"""No network or paid services. Verify attribution through the same routes as the buyer."""
from datetime import date,timedelta
from unittest import TestCase

import explore
import recognition_sources as registry
import reputation as rep
import selling_view
import sources
from test_explore import DemoAPI

DAY=date(2026,12,17)
DOC=dict(id=1,status='已读正文',url='https://source.example.org/1',published='2026-06-14')
FACT='青山食品有限公司生产的“青山火腿”入选山海美食榜。'
SUGGEST=dict(id=1,paragraph=3,food='青山火腿',subject='青山食品有限公司',badge='山海美食榜')
URL='https://guide.michelin.com/sg/zh_CN/shanghai-municipality/shanghai/restaurant/demo'
AGRI='https://shsys.moa.gov.cn/gzdt/202309/t20230921_6436985.htm'


class StoryAPI(DemoAPI):
    def ask(self,prompt,data,tokens=0):
        if prompt==explore.STORY_PLAN:return {'queries':['青山火腿 山海美食榜 名单']}
        if prompt==explore.STORY_PICK:return {'ids':[1]}
        if prompt==explore.STORY_EXTRACT:
            return {'mentions':[SUGGEST,dict(SUGGEST,food='编造的品牌')]}
        raise AssertionError('Unexpected model route')

    def search(self,q):
        self.words.append(q)
        return [dict(url=DOC['url'],title='青山火腿上榜',date='2026-06-13T16:00:00+00:00',authority=3)]

    def fetch(self,url):
        self.requests.append(url)
        return dict(title='青山火腿上榜',content='\n'.join(['青山火腿上榜','发布日期 2026-06-14',FACT,
            '未给出食材生产基地及供货时间，相关信息应由买手进一步核对。'*4]))


class SellingTests(TestCase):
    def test_all_presets_generate_real_queries(self):
        self.assertGreaterEqual(len(rep.TAGS),14)
        for tag in rep.TAGS:
            with self.subTest(tag=tag):
                plans=rep.plan(tag,[],DAY,[])
                self.assertTrue(any(tag in rep.tags(q) for q in plans))
                self.assertLessEqual(len(plans),5)
                self.assertFalse(any('after:' in q for q in plans))
        plans=rep.plan('米其林和非遗的酱油',['米其林 食材 牛肉'],DAY,[])
        self.assertTrue(all('酱油' in q for q in plans))
        self.assertIn('site:guide.michelin.com',' '.join(plans))
        self.assertIn('site:ihchina.cn',' '.join(plans))
        self.assertTrue(all('山姆' in q and '盒马' not in q
                            for q in rep.plan('山姆 牛肉',['盒马 牛肉'],DAY,[])))
        self.assertTrue(all('米其林' not in q for q in rep.plan('知名卖点，不要米其林',['米其林'],DAY,[])))
        self.assertIn('和田',rep.plan('和田红枣 地理标志',[],DAY,[])[0])

    def test_nonfruit_end_to_end_new_badge_and_followup(self):
        api=StoryAPI()
        data=explore.research(api,'寻找火腿的知名卖点',DAY,lambda _:None)
        self.assertEqual(data['targets'],[])
        self.assertEqual(len(data['sellingPoints']),1)
        hit=data['sellingPoints'][0]
        self.assertEqual((hit['tag'],hit['status'],hit['quote']),('山海美食榜',rep.CHECK,FACT))
        self.assertEqual(api.requests,[DOC['url']])
        self.assertTrue(any('青山食品有限公司' in q and '山海美食榜' in q for q in api.words))
        self.assertLessEqual(len(api.words),9)
        html=explore.render(data)
        self.assertIn('id="sellingPanel"',html)
        self.assertIn('"auto":true',html)

    def test_no_cross_sentence_or_doc_or_negation(self):
        for d in [dict(DOC,id=8),dict(DOC,status='仅搜索正文'),dict(DOC,published='2027-01-01')]:
            self.assertFalse(rep.from_paragraphs(d,{3:FACT},[SUGGEST],today=DAY))
        for line in [FACT.replace('入选','未入选'),FACT.replace('入选','计划入选'),
                     FACT.replace('入选','。另一家入选'),FACT.replace('青山食品','别家食品'),
                     FACT.replace('山海美食榜','其他榜'),FACT+'涉及砂糖橘。']:
            self.assertFalse(rep.from_paragraphs(DOC,{3:line},[SUGGEST],today=DAY))
        self.assertFalse(rep.from_paragraphs(DOC,{4:FACT},[SUGGEST],today=DAY))

    def test_unknown_show_requires_exact_name_and_attribution(self):
        task='《山海寻味》里的临安雷笋'
        self.assertTrue(rep.selling_mode(task))
        self.assertIn('山海寻味',rep.plan(task,[],DAY,[])[0])
        line='纪录片《山海寻味》拍摄了临安青山合作社采收临安雷笋的过程。'
        hint=dict(SUGGEST,food='临安雷笋',subject='临安青山合作社',badge='山海寻味')
        points=rep.from_paragraphs(DOC,{3:line},[hint],today=DAY)
        self.assertEqual((points[0]['tag'],points[0]['status']),('山海寻味',rep.CHECK))
        self.assertFalse(rep.from_paragraphs(DOC,{3:line},[dict(hint,badge='山海故事')],today=DAY))

    def test_named_shop_and_ordinary_marketing(self):
        line='青山食品有限公司生产的“青山火腿”已上架山姆会员店。'
        got=rep.from_paragraphs(DOC,{1:line})
        self.assertEqual((got[0]['tag'],got[0]['status']),('知名商超',rep.CHECK))
        self.assertFalse(rep.in_scope(got[0],'盒马精选火腿'))
        self.assertTrue(rep.in_scope(got[0],'山姆精选火腿'))
        self.assertTrue(rep.selling_mode('查浙江海鲜'))
        self.assertFalse(rep.tags('陈醋参展获金奖'))
        for text in [line.replace('已上架',word) for word in ('媲美','尚未上架','未上架','计划上架')]:
            self.assertFalse(rep.from_paragraphs(DOC,{1:text}))
        self.assertEqual(sources.pass_title('火腿的非遗制作技艺'),'知名卖点')
        self.assertEqual(sources.pass_title('砂糖橘入选熊猫指南'),'')
        self.assertEqual(sources.pass_title('米其林轮胎'),'')

    def test_guide_origin_is_never_a_supplier(self):
        text='店内的黄鱼、白蟹等每天从浙江东海直接引入。'
        doc=dict(DOC,url=URL,pageTitle='海味馆 – 上海市 - 米其林指南')
        hits=rep.from_paragraphs(doc,{1:text},today=DAY)
        self.assertEqual(len(hits),1)
        self.assertEqual((hits[0]['food'],hits[0]['subject'],hits[0]['scope']),('黄鱼、白蟹','海味馆','餐厅选材'))
        self.assertFalse(rep.from_paragraphs(DOC,{1:text},today=DAY))
        self.assertFalse(rep.from_paragraphs(doc,{1:'黄鱼、白蟹均为本店招牌菜。'},today=DAY))

    def test_explicit_fallback_only_and_expiration(self):
        def offline(url):raise ValueError('HTTP 202')
        entry=dict(kind='guide',url=URL,record=dict(restaurant='海味馆',excerpt='来自宁海的蛏子',checked=str(DAY)))
        store=registry.collect(DAY,offline,[entry],0)
        self.assertEqual(store['records'][0]['status'],rep.MANUAL)
        self.assertEqual(store['checks'][0]['error'],'HTTP 202')
        later=DAY+timedelta(days=31)
        self.assertFalse(registry.collect(later,offline,[entry],0)['records'])
        self.assertFalse(selling_view.prepare(dict(recognition=store),day=later)['records'])
        with self.assertRaises(ValueError):
            registry.collect(DAY,offline,[dict(entry,url=URL.replace('guide.michelin.com','evil.example.org'))],0)

    def test_published_system_not_candidate(self):
        raw='<meta name="ArticleTitle" content="农业农村部关于公布第七批中国重要农业文化遗产名单的通知"><meta name="PubDate" content="2023-09-21"><p>21.福建武夷岩茶文化系统</p><p>22.宁夏平原引黄灌溉农业系统</p>'
        def collect(html):
            return registry.collect(DAY,lambda url:html.encode(),[dict(kind='agriculture',url=AGRI)],0)['records']
        records=collect(raw)
        self.assertEqual(len(records),1)
        self.assertEqual((records[0]['food'],records[0]['subject']),('福建武夷岩茶','福建武夷岩茶文化系统'))
        self.assertFalse(collect(raw.replace('名单的通知','候选名单的公示')))
        self.assertFalse(collect(raw.replace('2023-09-21','2031-01-02')))

    def test_film_title_and_description(self):
        url='https://tv.cctv.com/2014/05/02/VIDE1399036518960528.shtml'
        t='[舌尖上的中国 第二季]浙江临安多味笋干'
        args=(t,url,'2014-05-02',str(DAY))
        self.assertEqual(rep.film_points(*args,'制成多味笋干。')[0]['food'],'浙江临安多味笋干')
        self.assertFalse(rep.film_points(*args,'其他节目。'))
        self.assertFalse(rep.film_points(t,DOC['url'],'',str(DAY),t))

    def test_registry_requires_the_actual_issuer_table(self):
        url='https://www.cnipa.gov.cn/art/2023/10/17/art_575_188020.html'
        raw='<meta name="ArticleTitle" content="核准企业使用地理标志专用标志"><meta name="PubDate" content="2023-10-17"><table><tr><td>序号</td><td>地理标志产品名称</td><td>企业名称</td></tr><tr><td>3</td><td>平遥牛肉</td><td>青山食品有限公司</td></tr></table>'
        def parse(s):
            return registry.details('registry',url,sources.parse(s.encode(),url),DAY)
        self.assertEqual(parse(raw)[0]['status'],rep.ARCHIVE)
        self.assertFalse(parse(raw.replace('企业名称','申请人')))
        self.assertFalse(parse(raw.replace('平遥牛肉','青山石雕')))

    def test_public_panel_filters_sensitive_fields_and_links(self):
        hit=rep.from_paragraphs(DOC,{3:FACT},[SUGGEST],today=DAY)[0]
        data={'sellingPoints':[dict(hit,privateNote='私人',quote='</script>'),dict(hit,url='javascript:alert(1)')]}
        prepared=selling_view.prepare(data)
        self.assertEqual(len(prepared['records']),1)
        self.assertNotIn('私人',str(prepared))
        html=selling_view.attach('<body></body>',prepared)
        self.assertIn(r'\u003c/script>',html)
        self.assertNotIn('javascript:alert(1)',html)
