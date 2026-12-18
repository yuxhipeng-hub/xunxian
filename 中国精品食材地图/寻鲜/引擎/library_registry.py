"""Rebuild attributed product records from the text layers of official annexes."""
import re,unicodedata
from pathlib import Path
from collections import Counter,defaultdict
from decimal import Decimal
from urllib.parse import urlsplit
from local_merge import D,INDEX,clean,validate,stamp,period,load
from registry_replay import describe,route,CODE
from local_nutrition import check
from local_highlights import valid_signal
from datetime import date

def normalized(s):
    return unicodedata.normalize('NFKC',s)

def sku(g,n):
    return 'lead-'+stamp([D[INDEX[g]]['path'],clean(n)])

def iter_doc(body,notice,url):
    # Split before extracting any value. Page breaks can occur inside a value or cultivar name.
    text=body.replace('\f','')
    day=re.search(r'/t(\d{4})(\d\d)(\d\d)_',url)
    if not day or urlsplit(url).hostname not in {'www.moa.gov.cn','zys.moa.gov.cn'}:return
    for part in re.split(r'(?:登记编号|登记号)[：:]',text)[1:]:
        m=re.match(r'('+CODE+r')作物种类[：:](.{1,14}?)品种名称[：:](.{1,26}?)申请者[：:]',part)
        if not m:continue
        code,crop,name=map(normalized,m.groups())
        if not code.startswith('GPD'+crop+'(') or not re.fullmatch(r'[\w·()‐-]{2,24}',name):continue
        if part.count('特征特性：')!=1:continue
        t=part.split('特征特性：',1)[1]
        t=re.split(r'第[一1]生长周期|产量表现|栽培技术|比对照|适宜种植|注意事项|亩产|对照品种|申请者|登记编号|撤销登记',t,1)[0]
        g=route(crop,name,t)
        if g not in INDEX or not clean(name) or name==g or 'GPD' in name:continue
        if re.search('供试砧木|饲草|仅供加工|专用砧木|观赏型',t[:125]):continue
        yield (int(notice),name,g,code,t,url,'-'.join(day.groups()))

def ratios(name,g,t):
    if g in ('大白菜','娃娃菜','甘蓝'):
        net=re.search(r'净菜率(?:为)?(\d{2}(?:\.\d+)?)%',t)
        if net and 50<=float(net[1])<=99.9:
            shape=next(iter(re.findall('球内叶[浅深橙金黄白绿]+色|叶球[浅黄绿白紫红]+色',t)), '')
            cycle=next(iter(re.findall(r'生长期\d{2,3}天',t)), '')
            note='，'.join(filter(None,[shape,cycle]))
            if note:return 'trait','登记试验净菜率'+net[1]+'%，'+note
    if g in ('甜瓜','西瓜','哈密瓜'):
        m=re.search(r'中心可溶性固形物(?:含量)?(?:为)?(\d{1,2}(?:\.\d+)?)%[，。、；]边(?:部)?可溶性固形物(?:含量)?(?:为)?(\d{1,2}(?:\.\d+)?)%',t)
        if m and 5<=Decimal(m[2])<=Decimal(m[1])<=24:
            gap=Decimal(m[1])-Decimal(m[2])
            if gap<=Decimal('1.50'):
                return 'comparison',f'同一登记材料的可溶性固形物，中心{m[1]}%、边部{m[2]}%，相差{gap}个百分点'
    if g=='花生':
        m=re.search(r'油酸(?:含量)?(\d{2}(?:\.\d+)?)%[，。；]亚油酸(?:含量)?(\d{1,2}(?:\.\d+)?)%',t)
        if m and Decimal(m[1])>=75 and Decimal(m[2])+Decimal(m[1])<=100:
            return 'trait',f'籽仁脂肪酸组成，油酸{m[1]}%，亚油酸{m[2]}%'
    if g in ('葡萄','桃','梨','苹果','橙子','柚子','橘子','杂柑','油桃','蟠桃'):
        m=re.search(r'可食率(?:为)?(\d{2}(?:\.\d+)?)%',t)
        if m and 60<=float(m[1])<100:
            highlight=next(iter(re.findall(r'果肉(?:质地)?(?:细腻|松脆|酥脆|脆嫩|[黄白红橙绿紫]+色)|易剥皮|极易剥皮|无核|易离核|耐贮藏|汁液多',t)),'')
            if highlight:return 'trait','登记材料可食率'+m[1]+'%，'+highlight
    return None

def supplement(t,g,fields,items):
    extras=[]
    if g in ('甜瓜','西瓜','哈密瓜'):
        for match in re.finditer(r'(中心|边部|边)可溶性固形物(?:含量)?(?:为)?(\d{1,2}(?:\.\d+)?)%',t):
            if 2<=float(match[2])<=26:extras.append([('中心'if match[1]=='中心'else '边部')+'可溶性固形物',match[2]+'%'])
        if len(extras)!=2 or extras[0][0]==extras[1][0] or not(0<=float(extras[0][1][:-1])-float(extras[1][1][:-1])<=10):extras=[]
        if 'taste' not in fields:
            m=re.search(r'(?:肉质口感|口感)([脆软糯甜香酥爽嫩、清汁多绵沙细腻]{2,12})(?:，|。|；)',t)
            if m:fields['taste']=m[1]
    if g in ('大白菜','甘蓝','娃娃菜') and 'maturity' not in fields:
        m=re.search(r'生长期\d{2,3}天',t)
        if m:fields['maturity']=m[0]
    # Never assume a dry weight basis, or convert Brix to sugars.
    for m in re.finditer(r'(?:^|[。；，、])((?:籽仁|籽粒|籽实)?(?:油酸|亚油酸|可滴定酸|总酸|直链淀粉|维生素E))(?:含量)?(?:为)?(\d{1,2}(?:\.\d{1,5})?)(%|毫克/100克|克/100克|毫克/千克|克/升)(?=[。；，、]|$)',t):
        k,v,unit=m.groups()
        if (float(v)==0 or ('油酸'in k and g not in ('花生','瓜子')) or ('酸'in k and '油酸'not in k and unit=='%' and float(v)>8)):continue
        extras.append([k,v+unit])
    counts=Counter(k for k,v in items+extras)
    return items+[v for v in extras if counts[v[0]]==1]

def possible_outlier(g,k,v):
    # Review triggers only, not legal or nutritional thresholds. Never fix suspected units by guessing.
    m=re.fullmatch(r'([0-9.]+)\s*(%|毫克/克|克/100克|毫克/100克)',v)
    if not m:return False
    x=float(m[1])
    if m[2] in ('%','克/100克'):
        if '蛋白' in k and (x>45 or (g=='土豆' and x>7)):return True
        if k=='赖氨酸' and x>1.5 or k=='粗纤维' and x>12:return True
        if k in ('总酸','可滴定酸') and x>2.5:return True
        if g=='土豆' and '淀粉' in k and x>35:return True
        if '油酸'in k and (x>95 or x<0.1):return True
    if k=='番茄素' and m[2]=='毫克/克' and x>0.35:return True
    return False

def build(files,known,held,prev_codes,withdrawn,*,fresh_notices):
    rows=[];tally=Counter();flags=[]
    for num,u,path in files:
        s=path.read_text('utf8')
        if '撤销登记' in s and not re.search('特征特性[：:]',s):
            withdrawn.update(normalized(x)for x in re.findall(CODE,s.replace('\f','')))
        for y in iter_doc(s,num,u):
            tally[num]+=1;rows.append(y)
    bucket=defaultdict(set)
    for no,n,g,code,t,u,day in rows:
        if code not in withdrawn:bucket[(g,clean(n))].add(code)
    facts=[];signals=[];nut=[];seen=set();news=Counter()
    for no,n,g,code,t,u,day in sorted(rows,key=lambda y:-y[0]):
        ident=(g,clean(n))
        if code in seen:continue
        if code in withdrawn or len(bucket[ident])!=1:
            flags.append([g,n,code,'公告撤销或同名多登记号',u]);continue
        seen.add(code)
        p=known.get(ident)
        if p:
            i=p['id']
            if p['name']!=n or i in held or p['lead'].get('otherCard') or p['lead'].get('ambiguous') or (prev_codes[i] and code not in prev_codes[i]):
                flags.append([g,n,code,'归属存疑或登记号冲突',u]);continue
        else:
            i=sku(g,n)
            if no not in fresh_notices:continue
        fields,items=describe(t,g)
        items=supplement(t,g,fields,items)
        for key,val in items[:]:
            if not possible_outlier(g,key,val):continue
            items.remove([key,val])
            flags.append([g,n,code,'指标基准待核 '+key+' '+val,u])
            if key in fields.get('sugar',''):
                fields['sugar']='，'.join(s for s in fields['sugar'].split('，') if key not in s)
                if not fields['sugar']:del fields['sugar']
        feat=ratios(n,g,t)
        scope='农业农村部第'+str(no)+'号公告 · '+code+'，限原登记材料，当前供货另核'
        if g in ('花生','小米','瓜子','高粱','豌豆','蚕豆'):scope+='，籽粒资料，干鲜口径依原表'
        attr=dict(goods=g,name=n,url=u,title=f'农业农村部第{no}号公告 · {n}',date=day,scope=scope)
        if no in fresh_notices:
            if p is not None and not prev_codes[i] and p['lead']['dimensions']>0 and len(n)<=2:continue
            if not p and not (items or feat or fields.get('taste') or fields.get('sugar') or fields.get('shipping')):
                flags.append([g,n,code,'只有农艺性状或规格等基础描述',u]);continue
            r=dict(attr,id=i if p else '',facts=fields,code=code)
            if validate(r):
                flags.append([g,n,code,validate(r),u]);continue
            facts.append(r);news[no]+=int(not p)
        elif not p or code not in prev_codes[i]:continue
        if feat:
            x=dict(attr,id=i,kind=feat[0],text=feat[1])
            if valid_signal(x,x):signals.append(x)
        if p:
            prior={(k,v.replace(' ','')) for k,v in p.get('_nut',())}
            items=[[k,v]for k,v in items if (k,v.replace(' ',''))not in prior]
        if items:
            x=dict(attr,id=i,kind='品种资料',items=items)
            if not check(x):nut.append(x)
    return facts,nut,signals,flags,news
