"""Offline import from already segmented official geographic indication annexes.
Input UTF-8 JSON maps one designated product name to [official_page_url, section_text].
Professional review remains necessary for multi-variety tables and geographical scope.
"""
from __future__ import annotations
import re,json,sys
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
from local_merge import classify,validate,PROV,CORE,BATCH,NAMES,INDEX,D
from local_cards import traits
from local_feeds import load,atomic,HOME
from harvest_details import DATE,period

def locality(t):
    body=re.search('三、产地范围([^。；]{3,210})',t)
    if body is None:return ''
    z=body[1].strip('：')
    if not PROV.match(z):return ''
    head=re.split(r'[东南西北](?:至|起|临|抵|接|界)|以[东南西北]|包括|涉及|所辖|范围|境内|现辖|行政|所属|全境|辖区|[（、，,：:；。]|等[一二三四五六七八九十0-9]|的',z)[0]
    ends=list(re.finditer('自治县|自治旗|自治州|县|市|区|盟|旗',head[:25]))
    if not ends:return ''
    if len(ends)>1 and (head[ends[-2].end():ends[-1].end()] in ('旧县','新县','城区','郊区') and head[ends[-2].end()-1]=='县'):ends.pop()
    head=head[:ends[-1].end()]
    if len(head)<4 or re.search(r'及|[和与]|保护|地理|产地|为|范围|[0-9]|辖|现|北部|中部|行政|沿海|水域|海域|一带|分布|位于|村|乡|农场|生产|全市|湖区|[址镇]内|区域|特定|包括|示范',head):return ''
    return head+('等' if re.search('、[^、]{1,8}(?:县|区|市|旗)',z) else '')

def collect(n,pair):
    g=classify(n)
    if not g or g=='木瓜' or n.endswith('金鲳鱼'):return
    url,t=pair
    source=urlsplit(url)
    if source.netloc!='www.cnipa.gov.cn' or source.scheme!='https' or not re.fullmatch(r'page=[1-9][0-9]{0,4}',source.fragment):return
    if '地理标志产品保护要求' in t or t.count('感官特')!=1 or t.count('三、产地范围')!=1:return
    sensory=re.search(r'感官特[色征][。：:]?(.{4,480}?)2[.．、]理化指标',t)
    if not sensory:return
    desc=sensory[1]
    data={}
    place=locality(t)
    if place:data['origin']=place
    if not re.search(r'[:：]|[（(][123一二三]|分别|①|分为|分成|品种|各类|鲜品|干品|干制|按.+分|[0-9][.、][^\d]|亚种|干菇|活体|活鱼|活禽|羊毛|屠宰|活猪|不同|公[羊牛鸡鸭鹅]|母[羊牛鸡鸭鹅]',desc):
        fields=traits(desc)
        if fields:
            for key,val in fields.items():
                if key not in ('spec','taste','appearance'):continue
                if any(c not in desc for c in val.split('，')):continue
                if re.search(r'鸡冠|四肢|体躯|体型|头部|鳃|体形|鳍|青壮|背部|头型|体色|每亩|优于|[()（）【】]|^的|肉用|食用方法|目前|[①②③]|不低于|异常',val):continue
                data[key]=val
    if D[INDEX[g]]['path'][0] in ('水果','蔬菜','食用菌','粮油杂豆','坚果干果','茶饮','调味品'):
        harvesting=re.search(r'（[四五六]）(?:采收|采摘|收获|采挖|采集|收割)([^（）]{3,80})',t)
        if harvesting:
            chunk=harvesting[1].split('。')[0]
            spans=DATE.findall(chunk)
            if len(spans)==1 and chunk.count('月')<=2 and not re.search('播种|定植|育苗|早熟|中熟|晚熟|分批|施肥|[春夏秋冬]季|品种|每隔|前[0-9]|消毒|之前|以后|之前|早于|次年同期|后至|≥|≤|个月|树龄|花期|生长期|[上下]半年|(?:月[0-9])|\\d年|节前|第一|第二|春茬|冬茬|秋茬',chunk):
                span=spans[0]
                if period(span) and len(span)>=2 and chunk.count('月')==span.count('月'):data['season']=span
    # Capture bounds exactly and only if this is a single, unqualified indicator block.
    phys=t[sensory.end():].split('3.安全')[0]
    if not re.search('[:：]|分别|系[；，。]|干品|鲜品|干制|鲜果|早熟|晚熟|[①②③]|[（(][123一二三]|品种|等级|表[123]|参照值|测定值|以上的|成熟度',phys):
        sugar=re.findall(r'(?:可溶性固形物|总酸|可滴定酸|可溶性总糖|总糖)(?:含量)?(?:≥|≤|＞|＜|不低于|不高于)\d{1,2}(?:\.\d{1,3})?[%％]',phys)
        if 0<len(sugar)<=2 and len(set(re.split('[≥≤＞＜不]',s)[0] for s in sugar))==len(sugar):
            data['sugar']='，'.join(sugar)
    if not data:return
    item=dict(id='',name=n,goods=g,url=url,date='',title=n+'地理标志产品保护要求',
               scope='地理标志保护要求，产地指保护地域，指标为标准，实际批次另核',facts=data)
    if not validate(item):return item

def convert(source,output):
    entries=load(source)
    records=[r for n,row in entries.items() if (r:=collect(n,row))]
    if not records:raise ValueError('附件中未找到可核对的条目')
    atomic(output,('\n'.join(json.dumps(r,ensure_ascii=False) for r in records)+'\n').encode('utf8'))
    print(len(records),len({r['goods'] for r in records}),Counter(k for r in records for k in r['facts']))
if __name__=='__main__':
    convert(Path(sys.argv[1]),Path(sys.argv[2]))
