"""Read composition only from the product's own measured cell. Keep the report apart from registration."""
import re
from datetime import date
from local_feeds import norm,clock

INDICATOR=re.compile(r'维生素|维他命|α-生育酚|生育酚|硫胺素|核黄素|烟酸|泛酸|叶酸|抗坏血酸|胡萝卜素|蛋白|膳食纤维|粗纤维|纤维素|氨基酸|亮氨酸|赖氨酸|精氨酸|苏氨酸|谷氨酸|天冬氨酸|丙氨酸|氨基丁酸|天门冬氨酸|多糖|淀粉|碳水化合物|总糖|蔗糖|可溶性糖|还原糖|果糖|葡萄糖|脂肪|粗脂肪|脂质|磷脂|亚麻酸|油酸|花生四烯酸|钙|铁|锌|硒|镁|钾|磷|锰|铜|钠|碘|多酚|茶多酚|儿茶素|花青素|黄酮|番茄红素|叶黄素|胶原蛋白|牛磺酸|二十碳五烯酸|二十二碳六烯酸|胆碱|水分|能量|热量|DHA|EPA|Omega|ω-|叶绿素|谷维素|甜菜碱|果胶|原花青素|虾青素|茶氨酸|糖醇|白藜芦醇|胆固醇',re.I)
UNIT=r'(?:[%％]|(?:kJ|kcal|千焦|千卡|IU|μg|ug|µg|mg|g|毫克|微克|克|ng)(?:/|·)(?:100|1)?(?:kg|g|千克|克|公斤|mL|L|毫升|升)(?:[-−]1)?)'
def number_unit(key,val):
    key=re.sub(r'\s+','',key).strip(':：')
    val=re.sub(r'\s+','',val).replace('µ','μ')
    m=re.fullmatch(r'(.+?)[（(]('+UNIT+')[）)]',key,re.I)
    if m:key=m[1]
    key=re.sub(r'^V(?:it\.?)?([ABCDEK]\d*)$',lambda s:'维生素'+s[1].upper(),key,flags=re.I)
    key=key.replace('维生素c','维生素C')
    if len(key)>25 or not INDICATOR.search(key) or re.search('总酸|参照|水分活度|残留|氰|无机砷|亚硝酸|污染|微生物|限量|霉|转化|标准|过氧|检测|参比|比值|比例|农药|重金属|氯化钠|酸价|菌落|磷酸盐|氧化钾|硝酸|药剂|亚硫酸|[<>]',key):return
    match=re.fullmatch(r'([≤≥]?\d{1,7}(?:\.\d{1,8})?)('+UNIT+')?',val,re.I)
    if not match:return
    unit=match[2] or (m[2] if m else '')
    if not unit or (m and match[2] and match[2].lower()!=m[2].lower()):return
    if unit in ('%','％','g/100g','克/100克') and float(match[1].lstrip('≤≥'))>100:return
    return [key,match[1]+('' if unit in ('%','％') else ' ')+unit.replace('％','%')]

def measure_tables(doc,product):
    panels=[]; area='登记'; subject=''; report_day=''; taken=''; sample=''; cultivar=''; sample_form=''; serial=0
    reversed_dates=False
    for table in doc.xpath('//table[not(.//table)]'):
        column=None
        for tr in table.xpath('./tr|./thead/tr|./tbody/tr'):
            a=[norm(e.text_content()) for e in tr.xpath('./th|./td')]
            if len(a)<2:continue
            field=a[0].strip('：: ').replace(' ','')
            if field=='产品名称':
                subject=a[1].replace(' ','')
                column=None;sample='';report_day='';taken='';area='登记';cultivar='';sample_form=''
            if field=='报告日期':
                # Receipt and report dates may be identical for different samples.
                serial+=1
                sample='';cultivar='';sample_form='';taken=''
            for field2,v in zip(a[2::2],a[3::2]):
                field2=field2.strip('：: ').replace(' ','')
                if field2 not in ('样品品种','样品状态'):continue
                v=v.rstrip('。')
                if not re.fullmatch(r'[\w·.、，,（）() -]{1,36}',v) or re.search(r'\d{7}|联系人|电话|地址|公司|合作社',v):continue
                if field2=='样品状态':sample_form=v
                else:cultivar=v
            if field in ('样品品种','样品状态'):
                column=None
                a[1]=a[1].rstrip('。')
                if not re.fullmatch(r'[\w·.、，,（）() -]{1,36}',a[1]) or re.search(r'\d{7}|联系人|电话|地址|公司|合作社',a[1]):continue
                if field=='样品品种':cultivar=a[1]
                else:sample_form=a[1]
                continue
            if field in ('报告日期','收样日期','样品名称'):
                column=None;area='报告'
                if field=='样品名称':sample=a[1].replace(' ','')
                else:
                    if field=='报告日期':report_day=''
                    else:taken=''
                    dm=re.fullmatch(r'(20\d{2})[-年/.](\d{1,2})[-月/.](\d{1,2})日?',a[1])
                    if dm:
                        try:day=date(*map(int,dm.groups())).isoformat()
                        except ValueError:continue
                        if day>clock()[:10]:continue
                        if field=='报告日期':report_day=day
                        else:taken=day
            if '实测值' in a:
                column=None
                if a.count('实测值')!=1 or not ('特征指标' in field or '营养品质' in field or field in ('一般性指标','特征性指标')):continue
                if subject!=product:continue
                if taken and report_day and taken>report_day:
                    reversed_dates=True
                    continue
                if area=='报告' and (not report_day or subject!=product or (sample and sample!=product)):continue
                column=a.index('实测值')
                caption='登记表实测值，检测日期未列' if area=='登记' else '营养品质鉴定报告'+('，收样 '+taken if taken else '')
                if area=='报告':
                    if cultivar:caption+='，样品品种 '+cultivar
                    if sample_form:caption+='，样品状态 '+sample_form
                key=(area,report_day,caption,serial)
                if not panels or panels[-1][0]!=key:panels.append((key,[]))
                continue
            if field.startswith('综合评价'):column=None
            if column is None or column==0 or len(a)<=column:continue
            nutrient=number_unit(a[0],a[column])
            if nutrient and nutrient not in panels[-1][1]:panels[-1][1].append(nutrient)
    result=[]
    for (section,day,caption,seq),items in reversed(panels):
        if not items or ((serial>1 or reversed_dates) and section=='登记'):continue
        if serial>1:caption+='，原件第'+str(seq)+'份报告'
        result.append(dict(kind='实测',scope=caption,date=day,items=items))
    return result
