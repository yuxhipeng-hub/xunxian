"""Regression cases for official single-variety sites and orchard calendars."""
from unittest import TestCase
from local_merge import county_lot,period

class CountyLotTests(TestCase):
    def setUp(self):
        self.row=dict(name='黑水瑞雪苹果',registered='瑞雪',goods='苹果',
            url='http://mtyx.aqsc.org/Home/Tpsj/index?id=unitTest',
            title='黑水瑞雪苹果 · 农产品质量安全中心 CAQS-MTYX-20250101',
            date='2025-01-01',facts=dict(origin='四川省阿坝州黑水县',season='10月',sugar='可溶性固形物15%',taste='酸甜适口'))
    def test_scoped(self):
        x=county_lot(self.row)
        self.assertEqual(set(x['facts']),{'origin','season'})
        self.assertIn('黑水瑞雪苹果',x['scope'])
        self.assertEqual(period(x['facts']['season']),[10])
    def test_unrelated(self):
        for patch in [dict(name='黑水苹果'),dict(registered='瑞雪、富士'),dict(name='黑水瑞雪苹果脆片'),
                      dict(url='https://example.org/'),dict(facts={'origin':'适宜种植四川省黑水县'}),
                      dict(facts={'season':'3月'}),dict(registered='其他')]:
            self.assertIsNone(county_lot(dict(self.row,**patch)),patch)
    def test_long_window(self):
        x=county_lot(dict(self.row,facts=dict(self.row['facts'],season='5月至11月')))
        self.assertEqual(set(x['facts']),{'origin'})
    def test_calendar(self):
        for v,expected in [('8月10日至9月30日',[8,9]),('12月26日至翌年2月8日',[12,1,2]),
                           ('3月4日至3月18日',[3]),('2月30日至3月1日',[]),
                           ('播种3月18日至4月22日',[]),('预计6月1日至7月4日',[]),
                           ('公示时间8月5日至8月25日',[]),('7月15日、9月4日',[7,9])]:
            self.assertEqual(period(v),expected,v)

    def test_notices_fill_gaps_without_replacing_official_fields(self):
        from local_merge import fact_priority
        full=dict(self.row,id='lead-'+'a'*24,scope='单品实查',facts={'taste':'细腻脆嫩'})
        old=dict(full,scope='认定申请公示',facts={'taste':'另一说法','origin':'四川省黑水县'})
        for entries in ([old,full],[full,old]):
            got=list(fact_priority(entries))
            self.assertEqual(got[0],full)
            self.assertEqual(got[1]['facts'],{'origin':'四川省黑水县'})
            self.assertEqual(got[1]['scope'],'认定申请公示')
        self.assertEqual(list(fact_priority([dict(old,id='lead-'+'b'*24),full])),[full])
        self.assertEqual(list(fact_priority([dict(old,id=''),dict(full,id='')])),[dict(full,id='')])
