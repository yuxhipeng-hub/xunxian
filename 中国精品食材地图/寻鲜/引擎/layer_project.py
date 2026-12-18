"""Create a catalogue reference per leaf. Never treat category reference data as a supplier batch."""
from collections import Counter
from datetime import date,datetime
from hashlib import sha1
import re
from buyer_evidence import DIRECTORY
from layer_evidence import (PROVINCES,MONTH,FLAVOR,TIMING,SHIP,names)
from layer_market import sources
from providers import SENSITIVE
from usage import estimate
from catalog_scan import CST
from urllib.parse import urlsplit

def numeric_month(value):
    numbers={x:str(i) for i,x in enumerate(['','一','二','三','四','五','六','七','八','九','十','十一','十二']) if x}
    return re.sub(r'(?<![一二三四五六七八九十])(?:十二|十一|[一二三四五六七八九十])(?=月)',lambda m:numbers[m[0]],value)

def bound(text,subject,value,*,timed=False):
    """Require an explicit subject in the same local assertion, not just the same article."""
    if not subject or not value:return False
    t,v,s=[re.sub(r'\s+','',x) for x in (text,value,subject)]
    for clause in re.split(r'[。！？；;|]',t):
        if s not in clause or v not in clause:continue
        a=clause.find(s);b=clause.find(v)
        if a==b or (timed and b<a):continue
        bridge=clause[a+len(s):b] if a<b else clause[b+len(v):a]
        if len(bridge)>38 or re.search('、|而|相比|对比|另外|其他|以及|分别|另一|早熟|晚熟|中熟|此外|[和与及]|，.{1,8}(?:梨|桃|瓜|果|柑|橙|李|枣|葡萄|荔枝|草莓|品种)',bridge):continue
        if timed:
            if re.search(r'播种|种植期|育苗|定植|授粉|花期|移栽|至今|推广|签约|挂牌|开会|预计|[年月]',bridge.replace('每年','')):continue
            if not re.search(TIMING.pattern+'|盛产|果期',clause[max(a,b-14):b+len(v)+12]):continue
            if len(list(MONTH.finditer(numeric_month(clause))))!=1:continue
        return True
    return False

_DAY=re.compile(r'(?<!\d)(0?[1-9]|1[0-2])月([0-3]?\d)[日号]')
def _harvest_days(s):
    """Collapse the day component only on a genuine, validated harvest range."""
    if not re.search(r'月\d+[日号]\s*(?:到|至|[-~–—～])',s):return s
    if re.search('播种|定植|花期|授粉|贮藏|移栽|预[计估测]|有望|公示|报名|报名截止|截至|发布时间|颁证',s):return ''
    if not re.search(r'月\d+[日号]\s*(?:到|至|[-~–—～])\s*(?:次年|翌年|来年)?(?:0?[1-9]|1[0-2])月',s):return s
    def to_month(m):
        date(2000,int(m[1]),int(m[2]))
        return str(int(m[1]))+'月'
    try:return _DAY.sub(to_month,s)
    except ValueError:return ''

def period(value):
    if not isinstance(value,str):return []
    value=value.removeprefix('时令 · ')
    if len(value)>88:return []
    value=re.sub('月(?:中下|上中|中上)旬','月中旬',value)
    if len(value)>40 and not re.search('[；，、;,]',value):return []
    value=re.sub(r'(?<!\d)(1[0-2]|[1-9])(?=、(?:1[0-2]|[1-9])月)',r'\1月',numeric_month(value))
    value=_harvest_days(value)
    if re.search('五一|次年同期|春节|节前|节后|国庆',value):return []
    if re.search('[；，、;,]',value):
        return sorted({m for part in re.split('[；，、;,]',value) for m in period(part)})
    if re.search('到年底|至年底|到年末|至年末',value):
        value=re.sub('(?:持续)?[至到]年[底末]','至12月',value)
    m=MONTH.search(value)
    if not m:return []
    if m[3]:
        if len(list(MONTH.finditer(value)))!=1:return []
        return [int(m[3])]
    lo,hi=int(m[1]),int(m[2])
    return list(range(lo,hi+1)) if lo<=hi else list(range(lo,13))+list(range(1,hi+1))

def project(i,rows,pred,market,price_refs):
    cat,sub,name=path=DIRECTORY[i]['path']
    sid='ref-'+sha1('/'.join(path).encode()).hexdigest()[:14]
    fields={}
    evidence=[]
    def eligible(r):
        if re.search('厂家批发|通货厂家|包邮|本发明|厂家直销|购买链接|微信咨询|家庭常备干货',r['text']):return False
        if any(a+'般' in r['text'] or '像'+a+'一样' in r['text'] for a in names(i)):return False
        return True
    def get(k):
        if type(k)==int and 0<k<=len(rows) and eligible(rows[k-1]):return rows[k-1]
    def attach(key,label,row,value):
        d=row['doc']
        if not value or not row['text']:return
        ev=dict(role=label,paragraph=row['paragraph'],source=d['site'],date=d['date'],url=d['url'],title=d['title'],text=row['text'],kind=d['kind'])
        index=next((j for j,r in enumerate(evidence) if r['url']==ev['url'] and r['text']==ev['text']),None)
        if index is None:
            index=len(evidence)
            evidence.append(ev)
        elif label not in evidence[index]['role']:
            evidence[index]['role']+=' · '+label
        fields[key]=dict(value=value,index=index)
    def check(key):
        value=pred.get(key)
        if isinstance(value,list) and len(value)>1:
            row=get(value[0])
            if row and all(isinstance(t,str) and len(t)<=40 for t in value[1:]):return row,value[1:]
        return None,[]
    base=get(pred.get('base'))
    if not base or not base['direct']:
        base=next((r for r in rows if r['direct'] and eligible(r)),None)
    if base and '；' in base['text'] and len([a for a in PROVINCES if a in base['text']])>=3:
        base=next((r for r in rows if r['direct'] and eligible(r) and '主产于' in r['text']),base)
    if not base:return
    attach('base','基础',base,name)
    area={}
    row,values=check('origin')
    if row:
        for level,t in zip(('province','city','county'),values):
            if t in PROVINCES:
                if 'province' in area:continue
                level='province'
            if level=='province':
                t=next((a for a in PROVINCES if t.startswith(a) and a in row['text']),t)
                if t not in PROVINCES:continue
            elif not re.fullmatch(r'[\u4e00-\u9fff]{2,12}',t):continue
            elif t.endswith(('镇','乡')):level='town'
            elif t.endswith(('县','区','旗')) and not t.endswith('地区'):level='county'
            if t in row['text'] and t not in area.values() and t!=name:
                area[level]=t
        if area:
            attach('origin','产区',row,' · '.join(area.values()))
        elif values and 2<=len(values[0])<=12 and values[0] in row['text'] and values[0]!=name:
            attach('origin','产地',row,values[0])
    row,values=check('taste')
    if not area and not fields.get('origin'):
        for candidate in rows:
            if not candidate['direct'] or not eligible(candidate):continue
            m=re.search(r'(?:原产于|主产于|原产地为|产于|产地位于|产自)('+'|'.join(PROVINCES)+')',candidate['text'])
            if m:
                area['province']=m[1]
                attach('origin','产区',candidate,m[1])
                break
    texture=[]
    if row and 2<=len(values[0])<=28 and values[0] in row['text'] and FLAVOR.search(row['text']):
        attach('taste','风味',row,values[0])
        texture=[x for x in re.split('[，、,；。]',values[0]) if 2<=len(x)<=12]
        for t in ['多汁','清甜','香甜','细腻','鲜美','脆爽','爽脆','软糯','甘甜','酸甜','浓郁','醇厚','鲜嫩','清香','嫩滑','酥脆','香浓']:
            if t in values[0] and t not in texture:texture.append(t)
    row,values=check('variety')
    if not row and isinstance(pred.get('variety'),list) and len(pred['variety'])==2:
        idx,val=pred['variety']
        if type(idx)==int and 0<idx<=len(rows) and isinstance(val,str) and val:
            original=rows[idx-1]
            first=re.split('[，,。；]',original['text'])[0]
            if val in first and eligible(dict(text=first)):
                row,values=original,[val]
    variety=''
    if (row and 2<=len(values[0])<=20 and values[0] in row['text'] and values[0] not in [*names(i),name]
        and not re.search(r'品种|杂交种|早熟种|进口|优质|普通|系列|及以上|等地|、|主要',values[0])
        and not (name=='桃' and '油桃' in values[0])):
        variety=values[0]
        attach('variety','品种线索',row,variety)
    row,values=check('season')
    windows=[]
    if row and len(values)==2 and re.search(TIMING.pattern+'|盛产期|产期',row['text']) and values[1] in row['text'] and values[0] in ('采收','收获','采摘','上市','供应','成熟','开捕','捕捞','采挖','盛产'):
        windows=period(values[1]) if bound(row['text'],variety or name,values[1],timed=True) else []
        if windows:attach('season','时令',row,values[0]+' · '+values[1])
    if variety:
        for field in ('origin','taste'):
            if field not in fields:continue
            txt=evidence[fields[field]['index']]['text']
            if not all(bound(txt,variety,w) for w in fields[field]['value'].split(' · ')):
                fields.pop(field)
                if field=='origin':area={}
                else:texture=[]
    row=get(pred.get('shipping'))
    if row and SHIP.search(row['text']) and (not variety or bound(row['text'],variety,SHIP.search(row['text'])[0])):
        attach('shipping','储运',row,'原文参考')
    if market:
        last=market['series'][-1]
        attach('price','行情',dict(doc=dict(title=market['source']+' · '+market['spec'],site=market['source'],date=last['date'],url=last['url'],kind='公开报价表'),
                paragraph=last['paragraph'],text=last['row']),str(last['price'])+' 元/kg')
    elif price_refs:
        d,n,t=max(price_refs,key=lambda x:x[0]['date'])
        attach('price','行情线索',dict(doc=d,paragraph=n,text=t),'口径待核')
    origin=fields.get('origin',{}).get('value','')
    if not variety and len(evidence)<3:
        extra=next((r for r in rows if r['direct'] and eligible(r) and r['doc']['url']!=base['doc']['url'] and len(r['text'])>=32),None)
        if extra:attach('more','补充资料',extra,name)
    refs=sorted({x['index'] for x in fields.values()})
    evidence=[evidence[idx] for idx in refs]
    for field in fields.values():field['index']=refs.index(field['index'])
    return dict(id=sid,name=name,category=cat,sub=sub,goods=name,origin=origin,province=area.get('province',''),
            varieties=[variety] if variety else [],owner='',ref=base['doc']['url'],stage='基础资料',
            advice='各项为分区参考，可能涉及不同品种和产地。尚未核样。',evidence=evidence,quality=dict(textures=texture),
            selection=dict(path=path,area=area,sources=[],cultivar='',aliases=DIRECTORY[i].get('aliases',[])),
            layers=fields,referenceMonths=windows,market=market or {})

def assemble(entries,selected,predictions,report,started):
    today=date.fromisoformat(report['asOf'])
    markets,refs,audience=sources(entries,today)
    products=[]
    coverage=[]
    documents={}
    terms=[]
    for job in entries:
        terms.append({k:job[k] for k in ('layer','query','error','hits')})
        for d in job['docs']:
            if d['url'] not in documents:
                documents[d['url']]=dict(id=len(documents)+1,title=d['title'],site=d['site'],date=d['date'],url=d['url'],status=d['kind'],dateOk=False,titleOk=False,reasons=[],error='')
    for d in report['docs']:
        if d['url'] in documents and d['status']!='未选读':
            documents[d['url']].update(status=d['status'],dateOk=d.get('dateOk',False),titleOk=d.get('titleOk',False),error=d.get('error',''),
                reasons=list(dict.fromkeys(r['reason'] for r in report['rejected'] if r['id']==d['id'])))
    for i,r in enumerate(DIRECTORY):
        rows=selected.get(i,[])
        p=project(i,rows,predictions.get(i,{}),markets.get(i),refs.get(i))
        if p:products.append(p)
        job=entries[i]
        assert job['layer']=='基础' and job['ids']==[i]
        coverage.append(dict(path=r['path'],query=job['query'],error=job['error'],hits=job['hits'],selected=len(rows),
                  id=p['id'] if p else '',fields=list(p['layers']) if p else [],sources=len(p['evidence']) if p else 0))
    if not products:raise ValueError('未取得任何可引用的基础资料，保留旧数据')
    counts=Counter(k for p in products for k in p['layers'])
    counts.update(dict(weeklyPrices=len(markets),series=sum(len(m['series'])>=2 for m in markets.values()),
                       audience=len(audience),searched=sum(not j['error'] for j in entries[:len(DIRECTORY)]),
                       items=len(products),urls=len(documents),extracts=sum(len(p['evidence']) for p in products),
                       pagesWithText=len({d['url'] for j in entries for d in j['docs'] if d['kind']=='搜索正文'})))
    dt=datetime.fromisoformat(started)
    usage=estimate(report['calls'],dt.weekday()<5 and (9<=dt.hour<12 or 14<=dt.hour<18))
    report['catalogue']=dict(products=products,coverage=coverage,pages=list(documents.values()),terms=terms,counts=dict(counts),
                             audience=audience,usage=usage,started=started)
    report['stats']['seconds']=round((datetime.fromisoformat(report['generated'])-dt).total_seconds(),2)
    return report
