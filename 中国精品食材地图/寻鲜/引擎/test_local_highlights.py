import unittest
from local_highlights import build, good, top_cell, trait

class FeatureTests(unittest.TestCase):
    def test_sizes_do_not_qualify(self):
        for s in ('平均单果重约90克，香甜','单穗重300g','无籽青柠 80-120克','特级果10斤装','特级分级门槛可溶性固形物≥19%'):
            for field in ['appearance','spec','sugar','taste']:
                self.assertFalse(trait(field,s))
        self.assertTrue(good('果实总糖为13.53克/100克。'))
        self.assertTrue(good('每100克总糖比对照多0.8克，总酸少0.47克。'))
        self.assertTrue(trait('sugar','果实可溶性固形物为12.4%'))
        self.assertTrue(trait('taste','果肉细腻、汁多，离核'))
        self.assertIsNone(top_cell([dict(kind='品类参考',items=[['维生素C','96 mg/100g']])]))

    def test_binding_and_ranking(self):
        def product(i):
            return dict(id=i,goods='梨',name='红玉',lead={'dimensions':0},layers={},evidence=[])
        source=dict(title='试验报告',url='https://example.org/p',scope='同地试验')
        base=dict(id='a',name='红玉',goods='梨',kind='comparison',text='本试验较对照早熟10天',**source)
        rows=[base,base,dict(base,id='b',goods='苹果'),dict(base,id='b',name='红玉1号'),dict(base,kind='award',text='新品种参展推介')]
        samples={i:[dict(kind='研究',items=[['维生素C',v+' mg/100g']],**source)] for i,v in [('a','5'),('b','500'),('c','9')]}
        index,notes,rejected=build([product(i) for i in 'abc'],samples,dict(signals=rows))
        self.assertEqual(len(rejected),3)
        self.assertEqual(len(index['a']['rows']),2)
        self.assertEqual(index['a']['rows'][0]['kind'],'comparison')
        self.assertEqual(index['b']['priority'],index['c']['priority'])
        self.assertGreater(index['a']['priority'],index['b']['priority'])
