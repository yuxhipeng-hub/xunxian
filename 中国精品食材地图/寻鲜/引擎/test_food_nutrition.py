"""Check that food composition remains attributable to one exact item and sample."""
from unittest import TestCase
from local_feeds import document
from food_measures import measure_tables,number_unit
from local_nutrition import compile_rows,highlight_rows,source_key
from test_local_monitor import NAME,URL

HTML="""<table>
<tr><td>产品名称</td><td>高青菠菜</td></tr>
<tr><td>报告日期</td><td>2025年1月3日</td></tr>
<tr><td>样品名称</td><td>高青菠菜</td></tr>
<tr><th>产品独特性营养品质</th><th>类比参照值</th><th>实测值</th></tr>
<tr><td>维生素C</td><td>99mg/100g</td><td>21.9mg/100g</td></tr>
<tr><td>钙</td><td>14mg/100g</td><td>42</td></tr>
<tr><td>可溶性糖（%）</td><td>33</td><td>1.07</td></tr>
</table>"""
P=dict(id='abc',goods='菠菜',name=NAME,lead={},category='蔬菜',layers={},evidence=[])
R=dict(id='abc',goods='菠菜',name=NAME,kind='实测',title='测试来源',scope='样本',url=URL,
       items=[['维生素C','21.9 mg/100g'],['可溶性糖','1.07%']],date='2025-01-03')

class NutritionTest(TestCase):
    def test_side_by_side_metadata_and_receipt(self):
        head='<tr><td>样品名称</td><td>高青菠菜</td>'
        page=HTML.replace(head,head+'<td>样品状态</td><td>一等品鲜样</td>')
        self.assertIn('一等品鲜样',measure_tables(document(page),NAME)[0]['scope'])
        front='<table><tr><td>产品名称</td><td>高青菠菜</td></tr><tr><th>一般性指标</th><th>实测值</th></tr><tr><td>维生素C</td><td>20mg/100g</td></tr></table>'
        page=page.replace(head,'<tr><td>收样日期</td><td>2025-02-03</td></tr>'+head)
        self.assertEqual(measure_tables(document(front+page),NAME),[])

    def test_two_same_day_lots_remain_separate(self):
        def sample(name,v):
            return HTML.replace('高青菠菜','产地番茄').replace('21.9mg/100g',v).replace(
              '<tr><th>产品独特性营养品质</th>',
              '<tr><td>样品品种</td><td>'+name+'</td></tr><tr><th>产品独特性营养品质</th>')
        rows=measure_tables(document(sample('红果一号','12mg/100g')+sample('粉果二号','18mg/100g')),'产地番茄')
        self.assertEqual(len(rows),2)
        self.assertIn('粉果二号',rows[0]['scope'])
        self.assertEqual(dict(rows[0]['items'])['维生素C'],'18 mg/100g')
        self.assertIn('红果一号',rows[1]['scope'])
        self.assertEqual(dict(rows[1]['items'])['维生素C'],'12 mg/100g')
        self.assertEqual(rows[0]['date'],rows[1]['date'])

    def test_column(self):
        rows=measure_tables(document(HTML),NAME)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['date'],R['date'])
        self.assertEqual(rows[0]['items'],R['items'])
    def test_sample_guard(self):
        for bad in (HTML.replace('报告日期','成文日期'),HTML.replace('2025年1月3日','2025年2月31日'),
                    HTML.replace('高青菠菜','同名商品',1),HTML.replace('类比参照值','实测值'),
                    HTML.replace('样品名称</td><td>高青菠菜','样品名称</td><td>另一品种')):
            self.assertFalse(measure_tables(document(bad),NAME))
    def test_unit(self):
        self.assertEqual(number_unit('Vc（mg/100g）','45.2'),['维生素C','45.2 mg/100g'])
        for k,v in [('铁','9'),('铁（mg/100g）','9g/kg'),('蛋白质','110%'),('氯化钠','3%')]:
            self.assertIsNone(number_unit(k,v))
    def test_binding(self):
        ref=dict(R,id='',kind='品类参考',name='生菠菜')
        out,exact,other,bad=compile_rows([P],[ref,dict(R,id='wrong'),dict(R,goods='青柠'),
                                              dict(R,name='另一品种'),dict(R,kind='品类参考')])
        self.assertEqual((len(exact),len(other),len(bad)),(0,1,4))
        self.assertFalse(list(highlight_rows([P],out['products'])))
        self.assertFalse(compile_rows([dict(P,lead=dict(ambiguous=True))],[R])[1])
    def test_deduplicate(self):
        x=dict(R,url=URL.replace('%2F','%2f'),items=R['items'][::-1])
        self.assertNotEqual(source_key(URL),source_key(URL.lower()))
        out,exact,_,_=compile_rows([P],[R,x,dict(R,date='2024-12-12')])
        self.assertEqual(len(exact),2)
        self.assertEqual(out['stats']['cells'],4)
        self.assertEqual(out['stats']['vitaminC'],1)
        self.assertEqual(out['products']['abc'][0]['date'],R['date'])
    def test_highlights(self):
        p=dict(P,layers=dict(sugar=dict(value='可溶性糖1.9%',index=0),taste=dict(value='清甜',index=0)),evidence=[dict(url=URL)])
        row=next(highlight_rows([p],{'abc':[R]}))
        self.assertIn('清甜',row)
        self.assertNotIn('可溶性糖1.9%',row)
        self.assertIn('1.07%',row[-2])
        self.assertIn(R['date'],row[-2])
