"""Reproducible tests of location, product attribution, freshness, and revalidation."""
import unittest
from unittest.mock import patch
from datetime import date,timedelta
from copy import deepcopy
from sources import short_hash,pass_title,FEEDS,read_column
from selection import enrich,unify,classify
from extract import page_info
from locations import check_place,TOWNS
import run

TODAY=date(2026,12,17)

def story(title,ps,lane='时令',back=0,key='',feed='watch'):
    item=dict(title=title,site='测试栏目',url='https://example.org/'+key,id=short_hash(key+title),feed=feed,lane=lane,
        via='回查',published=(TODAY-timedelta(days=back)).isoformat(),regionText=ps[0],fingerprint=short_hash(str(ps)))
    a,err=classify(item,ps)
    if not a:return dict(item,status='exclude',error=err)
    return enrich(dict(item,**a,status='lead'),ps)

def farm(p='近日，秀洲区油车港镇青禾草莓园的头茬红颜草莓已成熟，入口脆甜。',back=0):
    return story('秀洲草莓采收上市',[p],back=back)

class Selection(unittest.TestCase):
    def test_one_town_many_names(self):
        self.assertGreater(len(TOWNS['白鹤镇']),1)
        a=check_place(dict(province='上海',district='青浦区',location='白鹤镇'))
        b=check_place(dict(province='浙江',district='天台县',location='白鹤镇'))
        self.assertTrue(a['ok'] and b['ok'])
        self.assertNotEqual(a['countyCode'],b['countyCode'])
        self.assertNotEqual(a['address'],b['address'])

    def test_explicit_town_and_village(self):
        r=check_place(dict(province='江西',district='信丰县',location='嘉定镇龙虎村'))
        self.assertTrue(r['ok'])
        self.assertIn('赣州市',r['address'])
        self.assertFalse(check_place(dict(province='江西',district='信丰县',location='嘉定镇不存在的村'))['ok'])

    def test_town_not_invented(self):
        a=check_place(dict(province='浙江',district='建德市',location='路边村'))
        self.assertTrue(a['ok'])
        self.assertFalse(a['townExplicit'])
        self.assertNotIn('杨村桥镇',a['address'])

    def test_dont_use_other_district(self):
        s=story('温州红美人采摘地图',['文成县黄坦镇的甜心庄园，红美人正处采摘期。',
           '苍南是红美人产区。灵溪镇青山家庭农场种有红美人，今年进入采收旺季。'])
        results={x['owner']:x for x in unify([s],TODAY)}
        self.assertEqual(results['青山家庭农场']['district'],'苍南县')
        self.assertEqual(results['甜心庄园']['district'],'文成县')
        self.assertNotEqual(results['青山家庭农场']['geo']['town'],results['甜心庄园']['geo']['town'])

    def test_dont_assume_one_town(self):
        s=story('草莓成熟季',['白鹤镇青石家庭农场头茬草莓成熟，入口脆甜。'])
        self.assertEqual(unify([s],TODAY),[])

    def test_reverse_place_and_scope(self):
        s=story('平阳红美人集中上市',['万源家庭农场坐落于平阳县麻步镇兴民村，主打红美人，已进入采摘期。'])
        self.assertEqual(unify([s],TODAY)[0]['location'],'平阳县麻步镇兴民村')

    def test_exhibition_not_origin(self):
        a=story('麻阳农产品亮相农博会',['在长沙举行的农业博览会上，麻阳果源农业有限公司选送的锦秀冰糖橙、麻阳丰产农业有限公司选送的鸡蛋均荣获产品金奖。'])
        z=unify([a],TODAY)
        self.assertEqual(len(z),1)
        self.assertEqual((z[0]['role'],z[0]['rank'],z[0]['location']),('送样单位',2,''))
        self.assertNotIn('长沙',z[0]['district'])

    def test_appraisal_from_a_column_without_a_watch_url(self):
        title='安远开展脐橙品质品鉴活动'
        self.assertEqual(pass_title(title),'展评')
        a=story(title,['安远县举行了脐橙评比活动。','安远县青禾农业有限公司选送的脐橙斩获金奖。'],lane='产区',feed='ay')
        a['via']='展评'
        self.assertEqual(a['kind'],'样品评比')
        hit=unify([a],TODAY)[0]
        self.assertFalse(hit['refOnly'])
        self.assertEqual((hit['rank'],hit['level']),(2,'待查果园'))

    def test_warehouse_not_farm(self):
        for place in ['会展中心','注册地址','采购方','冷库','分拣车间']:
            self.assertFalse(unify([farm('这里是'+place+'，秀洲区油车港镇青禾草莓园头茬草莓已成熟，入口脆甜。')],TODAY))

    def test_sold_is_a_blocker(self):
        z=unify([farm('秀洲区油车港镇青禾草莓园头茬草莓已经成熟，入口脆甜，但全订出去了。')],TODAY)[0]
        self.assertEqual(z['rank'],3)
        self.assertEqual(z['stage'],'暂缓')

    def test_harvest_window_elapsed(self):
        f=farm('秀洲区油车港镇青禾草莓园头茬草莓已成熟，入口脆甜，采摘期可延续至11月底。')
        self.assertEqual(unify([f],TODAY)[0]['rank'],3)

    def test_second_facility_does_not_promote_first(self):
        f=farm('秀洲区油车港镇青禾草莓园种有红颜，山下采摘基地头茬草莓入口脆甜。')
        self.assertFalse(any(x['rank']<2 for x in unify([f],TODAY)))

    def test_weak_quality_and_prediction(self):
        for p in ['秀洲区油车港镇青禾草莓园头茬草莓陆续上市。',
                  '秀洲区油车港镇青禾草莓园头茬草莓预计下月成熟，入口脆甜。',
                  '秀洲区油车港镇青禾草莓园头茬草莓成熟，隔壁的草莓入口脆甜。']:
            self.assertFalse(any(x['rank']<2 for x in unify([farm(p)],TODAY)))
        self.assertEqual(unify([farm()],TODAY)[0]['rank'],1)
        self.assertEqual(unify([farm(back=15)],TODAY)[0]['rank'],2)

    def test_address_needs_subject_crop_and_area(self):
        other=story('秀洲农旅',['青禾草莓园坐落于油车港镇田园路8号，常年种植草莓。'],'地点')
        other['relations']=[dict(role='农场门牌',name='青禾草莓园',place='油车港镇田园路8号',
             evidence=dict(text='青禾草莓园坐落于油车港镇田园路8号，常年种植草莓。',literal='青禾草莓园',role='农场地址',paragraph=1))]
        self.assertEqual(unify([farm(),other],TODAY)[0]['level'],'门牌')
        for key,value in [('name','青禾草莓专业合作社'),('place','白鹤镇九号')]:
            edited=deepcopy(other)
            edited['relations'][0][key]=value
            self.assertEqual(unify([farm(),edited],TODAY)[0]['level'],'乡镇')
        conflict=deepcopy(other)
        conflict['relations'][0]['place']='油车港镇田园路9号'
        tied=unify([farm(),other,conflict],TODAY)[0]
        self.assertEqual((tied['rank'],tied['level']),(2,'乡镇'))

    def test_repeated_report_is_one_owner(self):
        repeat=deepcopy(farm())
        repeat['id']='two'
        entries=unify([farm(),repeat],TODAY)
        self.assertEqual(len(entries),1)
        self.assertEqual(len(entries[0]['articles']),2)

    def test_address_only_mention_does_not_refresh_taste(self):
        recent=farm('近日，秀洲区油车港镇青禾草莓园头茬草莓上市。')
        for docs in ([recent,farm(back=15)],[farm(back=15),recent]):
            self.assertEqual(unify(docs,TODAY)[0]['rank'],2)
        self.assertEqual(unify([farm(back=14),recent],TODAY)[0]['rank'],1)

    def test_tasting_verb_is_not_quality(self):
        for text in ('咬一口，感觉很酸','尚未检测可溶性固形物','口感不够清甜。'):
            s=farm('秀洲区油车港镇青禾草莓园头茬草莓已成熟，'+text)
            self.assertEqual(unify([s],TODAY)[0]['rank'],2)

    def test_acreage_not_a_second_farm(self):
        s=farm('秀洲区油车港镇青禾草莓园，460多亩果园迎来草莓采收，入口脆甜。')
        self.assertEqual(unify([s],TODAY)[0]['rank'],1)

    def test_sugar_content_not_from_cultivar(self):
        cultivar=story('金斗香番石榴',['果肉细嫩，正造果可溶性固形物含量8.9%、二造果可溶性固形物含量12.0%。'],'研究',feed='gdfruit')
        self.assertEqual(cultivar['kind'],'品种性状')
        self.assertEqual(unify([cultivar],TODAY),[])
        self.assertIn('12.0%',next(k for k in cultivar['facts'] if k['role']=='可溶性固形物')['text'])
        self.assertNotIn('糖度',str(cultivar['facts']))

    def test_missing_headline_and_market(self):
        t='库车“果二代”的宁波生意经'
        self.assertTrue(pass_title(t))
        x=story(t,['阿克苏冰糖心苹果到货，宁波果品批发市场有货。'])
        self.assertEqual(x['kind'],'市场行情')
        self.assertFalse(unify([x],TODAY))

    def test_venue_dates_are_not_publication_dates(self):
        f=next(f for f in FEEDS if f.key=='fair')
        doc='<li><a href="/plandetail/zh/54321.html">中国绿色食品博览会</a><span>2026年12月11日</span></li>'.encode()
        row=read_column(f,f.url,doc)[0]
        self.assertEqual((row['stamp'],row['eventStart']),('','2026-12-11'))
        template='<html><head><meta name="publishdate" content="2026-10-12"></head><body><div class="exhibition_xx1"><div class="title_h3_nzg">中国绿色食品博览会</div><div class="con"><div class="p">开闭馆时间段：2026年12月11日—12月13日</div><div class="p">展览说明：现场展示农产品。</div></div></div></body></html>'
        self.assertEqual(page_info(template.encode(),row,TODAY)[0]['published'],'2026-10-12')
        with self.assertRaises(ValueError):page_info(template.replace('11日','16日').encode(),row,TODAY)

    def test_304_needs_confirmed_validator(self):
        a=farm()
        a.update(validators={'ETag':'"abc"'},window=30,stamp='',bodyRead='2026-12-11')
        t={**a,'title':'','stamp':''}
        old={short_hash(a['url']):a}
        def call(*a):return None
        with patch.object(run,'download',call):
            x=run.acquire(t,call,TODAY,old,lambda s:None)
            self.assertTrue(x['confirmed304'])
            self.assertEqual(x['bodyRead'],'2026-12-11')
            y=run.acquire(t,call,TODAY,{},lambda s:None)
            self.assertEqual(y['status'],'error')
            y=run.acquire(t,call,TODAY+timedelta(days=31),old,lambda s:None)
            self.assertEqual(y['status'],'error')

if __name__=='__main__':unittest.main()
