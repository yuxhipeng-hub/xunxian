import unittest
from local_cards import parse_card,group_of,harvest_months,card_fact
from harvest_details import period
class CountySample(unittest.TestCase):
    def parse(self,name='南山蜜桃',var='湖景蜜露',sample='南山蜜桃',report='2025-07-21',duplicate=False):
        top=[('证书编号','CAQS-MTYX-20250987'),('产品名称',name),('品种名称','湖景蜜露'),('收获时间','7月初'),('产品类别','桃'),('颁证日期','2025-10-21')]
        lines=[('报告日期',report),('收样日期','2025-07-19'),('样品名称',sample),('样品状态','鲜品'),('样品品种',var),('样品外在特征描述','果形圆，汁多，风味浓郁')]
        page='<table>'+''.join('<tr><td>'+k+'</td><td>'+v+'</td></tr>'for k,v in top+lines*(1+int(duplicate)))+'</table>'
        return parse_card(page,'http://mtyx.aqsc.org/Home/Tpsj/index?id=ab987gfjk')
    def test_one(self):
        c=self.parse()
        self.assertIn('汁多',c['sampleTaste']['value'])
        self.assertIn('2025-07-21',card_fact(c)['scope'])
    def test_guard(self):
        for args in [dict(sample='桃'),dict(var='其他桃'),dict(report='2025-07-10'),dict(report='2025-02-30'),dict(duplicate=True)]:
            self.assertNotIn('sampleTaste',self.parse(**args))
    def test_class(self):
        self.assertEqual(group_of('七里海河蟹','绒螯蟹'),'大闸蟹')
        self.assertIsNone(group_of('七里海河蟹','蟹酱'))
        self.assertNotEqual(group_of('双柏人参果','人心果'),'人参果')
        self.assertNotEqual(group_of('宾川滇橄榄','余甘子'),'橄榄')
    def test_points(self):
        for a,b in [('四月底五月初',[4,5]),('4月初与10月末',[4,10]),('全年产出',list(range(1,13))),('播种4月与10月',[]),('24月龄',[])]:
            self.assertEqual(period(harvest_months(a)),b)
