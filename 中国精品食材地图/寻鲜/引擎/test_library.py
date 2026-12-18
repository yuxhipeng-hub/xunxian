import tempfile,unittest,json
from pathlib import Path
from collections import defaultdict
from library_registry import iter_doc,build,ratios,possible_outlier,sku
from library_export import eligibility,printable
from local_merge import library_index,repair_area,validate

MOA='https://www.moa.gov.cn/govpublic/nybzzj1/202407/t20240718_6459306.htm'
PROOF='https://www.cnipa.gov.cn/attach/0/20250826010509.pdf#page=70'
def notice(name,serial=1,desc='果肉红色。口感脆甜。中心可溶性固形物12.5%，边部可溶性固形物11.0%。'):
    return f'登记编号：GPD西瓜(2024){serial:06d}作物种类：西瓜品种名称：{name}申请者：样例。特征特性：{desc}栽培技术：其他品种维生素C含量10毫克/克。'
class LocalLibraryTest(unittest.TestCase):
    def test_split_and_scope(self):
        v=notice('一号').replace('12.5','12.\f5')+notice('二号',2,'果肉黄色。比对照果肉红色。')
        first,second=iter_doc(v,807,MOA)
        self.assertNotIn('维生素',first[4]);self.assertNotIn('红色',second[4])
        self.assertEqual(list(iter_doc(v,807,'https://untrusted.invalid/t20240718_6459306.htm')),[])
        self.assertIn('1.5个百分点',ratios(first[1],first[2],first[4])[1])
    def test_withdrawal_and_homonym(self):
        with tempfile.TemporaryDirectory()as d:
            a=Path(d)/'test.txt';b=a.with_name('withdraw.txt')
            a.write_text(notice('红样')+notice('红样',2)+notice('撤样',3)+notice('保留样',4),'utf8')
            b.write_text('撤销登记GPD西瓜（2024）000003','utf8')
            rows,nutrients,s,_,_=build([(807,MOA,a),(808,MOA,b)],{},set(),defaultdict(set),set(),fresh_notices={807})
            self.assertEqual([x['name']for x in rows],['保留样'])
            self.assertEqual(nutrients[0]['id'],sku('西瓜','保留样'))
            self.assertEqual(s[0]['id'],nutrients[0]['id'])
    def test_source_must_match(self):
        p=dict(id='a',goods='苹果',name='测试苹果',lead={},layers={'origin':dict(index=0,value='甲村')},evidence=[dict(url=PROOF)])
        r=dict(id='a',goods='苹果',name='测试苹果',facts={'origin':'甲村、乙村'},url=MOA,was='甲村',title='甲村苹果',scope='原表范围')
        self.assertFalse(repair_area(p,r))
        r['url']=PROOF
        self.assertTrue(repair_area(p,r));self.assertFalse(repair_area(p,r))
        self.assertEqual(p['origin'],'甲村、乙村')
    def test_index_never_joins_similar_names(self):
        with tempfile.TemporaryDirectory()as d:
            f=Path(d)
            (f/'regional.jsonl').write_text('\n'.join(json.dumps(dict(name=n,url=PROOF,extra=True))for n in ('红样','红样二号')),'utf8')
            (f/'leads.jsonl').write_text(json.dumps(dict(id='x',goods='梨',name='红样',url=MOA)),'utf8')
            m=library_index(f,[dict(id='x',name='红样',goods='桃',lead={})])
            self.assertEqual([x['name']for x in m['outside']],['红样二号'])
            self.assertEqual(m['visits'],[])
    def test_outlier_and_wrong_species(self):
        self.assertTrue(possible_outlier('土豆','蛋白质','75%'))
        self.assertFalse(possible_outlier('花生','油酸','75%'))
        self.assertEqual(validate(dict(goods='鳙鱼',name='江川大头鱼',url=PROOF,title='保护要求',facts={'taste':'肉质鲜嫩'})),'分区核对')
    def test_readiness(self):
        r=dict(hold='',details=3)
        self.assertNotEqual(eligibility(r,{},[{'kind':'糖酸指标'}],[1]),'可对照')
        self.assertEqual(eligibility(r,{},[{'kind':'风味质地'}],[1]),'可对照')
        self.assertEqual(eligibility(dict(r,hold='存疑'),{},[{'kind':'风味质地'}],[1]),'归属待核')
        self.assertTrue(printable(' =1+3').startswith("'"))
