"""Project verified excerpts onto the buyer's schema. Never consume model-supplied values."""
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from providers import SENSITIVE
from locations import full_county

TERMS = json.loads((Path(__file__).resolve().parents[3] / '产品策划' / '04-检索交接' /
                    '目录与标签.json').read_text(encoding='utf-8-sig'))
DIRECTORY = TERMS['catalog']
TAGS = {tag for group in TERMS['tagGroups'].values() for tag in group}
FRUIT = [r for r in DIRECTORY if r['path'][0] == '水果']
METHOD = re.compile(r'立体基质(?:栽培)?|基质栽培|设施大棚|露地(?:栽培)?|温室|大棚|避雨栽培|设施栽培')
FACTORS = re.compile('昼夜温差|光照|土壤|海拔|水源|日照|积温|砂壤土|火山岩|沙质土')
DENY = re.compile('预计|拟于|尚未|未能|未达|去年|上年|往年|计划|有望|不代表|并非|否认|示例|模拟|其他品种|别家|隔壁|全县|全镇|对照组|预估|未开始|并未|不在|已售罄|不宜')
NUMBER = r'(\d+(?:\.\d+)?)'
DATE = r'(20\d{2}[-./年]\d{1,2}[-./月]\d{1,2}日?)'
SPEC = re.compile(r'特级果?|精品级|一级果?|优选级|优等果?|[ABS]{1,3}级|\d{2,3}[-~至]\d{2,3}(?:克|mm|毫米)')
PRICE = re.compile(r'批发(?:均价|价格|价|报价)[为是：:\s]*' + NUMBER + r'\s*元\s*[/／每]\s*(公斤|千克|kg|斤)(?!\w*[装箱])', re.I)
SAMPLE = re.compile(r'(?:样本量?|有效问卷|受访者|调查人数|样本数|[nN])[共为：:=\s]*(\d+)\s*(?:份|人|个|件|批)?')


def path_for(product):
    name = product['goods']
    for row in FRUIT:
        if name in [row['path'][2], *row.get('aliases', [])]:
            return row['path']
    for row in FRUIT:
        if set(product['varieties']) & set(row.get('cultivars', [])):
            return row['path']
    matches = [r['path'] for r in FRUIT if name.endswith(r['path'][2])]
    return max(matches, key=lambda p: len(p[2]), default=['水果', product['sub'], name])


def source_id(ev):
    return sha256(json.dumps([ev['url'],ev['paragraph'],ev['text']],ensure_ascii=False).encode()).hexdigest()[:18]


def add_source(selection, ev):
    sid = source_id(ev)
    if not any(v['id'] == sid for v in selection['sources']):
        selection['sources'].append(dict(id=sid, title=ev['title'], url=ev['url'], date=ev['date'],
                                         paragraph=ev['paragraph'], excerpt=ev['text']))
    return sid


def initialize(p, row, today):
    geo = row['geo']
    town = geo.get('town','') if geo.get('townExplicit') else ''
    village = row.get('village','')
    loc = row.get('location','')
    if not village and town and loc.startswith(town) and loc.endswith('村'):
        village = loc[len(town):]
    area = dict(province=p['province'], city=geo.get('city',''), county=row['district'],
                town=town, village=village, code=geo.get('countyCode',''), codeLevel='县',
                reference=geo.get('ref',''))
    p['selection'] = sel = dict(path=path_for(p), area=area, sources=[],
                                cultivar=p['varieties'][0] if len(p['varieties']) == 1 else '')
    for ev in p['evidence']:
        if ev['date'] and ev['url']:
            add_source(sel, ev)
            if belongs(p,ev['text']) and ev['date'][:4] == str(today.year):
                method = METHOD.search(ev['text'])
                if method and not DENY.search(ev['text']):
                    sel.setdefault('method',method[0])


def belongs(p,text):
    sel = p['selection']
    cv = sel['cultivar']
    return bool(p['owner'] and p['owner'] in text and
                (cv in text if cv else p['goods'] in text.replace(p['owner'],'')))


def norm_date(stamp):
    try:
        return date(*map(int, re.findall(r'\d+',stamp)))
    except (ValueError,TypeError):
        return None


def month_range(text, label):
    # Only a range explicitly labelled in this clause can set a calendar band.
    m = re.search(label+r'(?:月份|期|月)?[为是从在：:\s]*(?<!\d)(1[0-2]|[1-9])(?:月?\s*[-–—~至到]\s*(?:次年)?(1[0-2]|[1-9]))?月(?!\d)',text)
    if not m:
        return []
    lo,hi = int(m[1]),int(m[2] or m[1])
    return list(range(lo,hi+1)) if lo<=hi else list(range(lo,13))+list(range(1,hi+1))


def add_season(sel, text, sid, today):
    method = METHOD.search(text)
    if not method or not sel['cultivar'] or not re.search(str(today.year)+r'年|今年|本年度',text):
        return False
    if sel.get('method') and sel['method'] != method[0]:
        return False
    changed = False
    for key,pattern in [('peak',r'(?:最佳赏味|最佳食用|最佳鲜食|最佳品尝)'),
                        ('supply',r'(?:供应|可供|供货)'),('harvest',r'(?:采收|采摘)')]:
        values = month_range(text,pattern)
        if values and (key not in sel or sel[key]==values):
            sel.update(year=str(today.year),method=method[0])
            sel[key] = values
            sel[key+'SourceId'] = sid
            if key=='peak':
                sel['peakNote'] = text
            changed = True
    return changed


def score(text, label, maximum):
    units = r'(?:分|/5(?!\d))' if maximum==5 else r'(?:分|/100(?!\d)|%|％)'
    m = re.search(label+r'(?:得分|评分)?[为是：:\s]*'+NUMBER+r'\s*'+units,text)
    if m and float(m[1]) <= maximum:
        return float(m[1])


def add_samples(sel, text, sid, scope):
    sample = SAMPLE.search(text)
    if not sample or not 0 < int(sample[1]) <= 10_000_000 or not sel['cultivar']:
        return False
    n = int(sample[1])
    changed = False
    if ('百分制' in text or '满分100分' in text) and re.search(r'批次(?:号)?[：:\s]*[A-Za-z0-9_-]{2,32}',text):
        basis = re.search(r'(?:评测口径|评测方法|评测标准|方法)[：:为 ]*([^，,。；;]{2,36})',text)
        values = {k:score(text,v,100) for k,v in [('taste','品鉴'),('arrival','到货'),('fit','禀赋适配')]}
        if basis and all(x is not None for x in values.values()):
            sel['metrics'] = dict(**values,n=n,basis=basis[1],sourceId=sid)
            changed = True
    market = scope['market']
    cities=[m for m in TERMS['markets'] if m in text and m!='通用']
    if market in text and len(cities)<=1 and re.search('偏好|问卷|消费者|受访',text):
        for tag in scope['tags']:
            value = score(text,re.escape(tag)+r'(?:偏好率?|占比)?',100)
            if value is None or not re.search('百分制|满分100分|[%％]|/100',text):
                continue
            prefs = sel.setdefault('preferences',[])
            if not any(r['market']==market and r['tag']==tag and (r['sourceId']==sid or
                       any(s['id']==r['sourceId'] and s['excerpt']==text for s in sel['sources'])) for r in prefs):
                prefs.append(dict(market=market,tag=tag,value=value,n=n,sourceId=sid))
            changed = True
    return changed


def add_market(p, ev, sid, today):
    text = ev['text']
    if not p['selection']['cultivar']:
        return False
    dates = [norm_date(s) for s in re.findall(DATE,text)]
    if not dates or any(d is None or d>today or d.isoformat()>ev['date'] for d in dates):
        return False
    site = urlsplit(ev['url']).hostname
    spec = SPEC.search(text)
    price = PRICE.search(text)
    if price and spec and len(dates)==1 and len(PRICE.findall(text))==1 and len(SPEC.findall(text))==1:
        if (today-dates[0]).days>30 or re.search('零售|指导价|收购价|建议价|最低价|最高价|不含税',text):
            return False
        unit_price=round(float(price[1])*(2 if price[2]=='斤' else 1),4)
        if not 0 < unit_price <= 10_000_000:
            return False
        m = p.setdefault('market',{})
        if m.get('series') and (m['spec']!=spec[0] or m['source']!=site):
            return False
        points = m.setdefault('series',[])
        stamp = dates[0].isoformat()
        if any(v['date']==stamp for v in points):
            return False
        points.append(dict(date=stamp,price=unit_price,sourceId=sid,url=ev['url']))
        points.sort(key=lambda v:v['date'])
        m.update(source=site,spec=spec[0],url=points[-1]['url'])
        return True
    if len(dates)!=2 or dates[0]>dates[1] or '去重' not in text or '未去重' in text or '评价' not in text:
        return False
    counts = {}
    for k,word in [('positive','正向|好评'),('neutral','中性|中评'),('negative','负向|差评')]:
        m = re.search('(?:'+word+r')(?:评价)?[：:为\s]*(\d+)条',text)
        if not m:
            return False
        counts[k] = int(m[1])
    total = sum(counts.values())
    if not 0 < total <= 10_000_000:
        return False
    declared = re.search(r'(?:共|总计|合计|评价数)[为：:\s]*(\d+)条',text)
    if declared and int(declared[1])!=total:
        return False
    topics = [dict(name=name,count=int(count),tone=tone) for tone,name,count in
              re.findall(r'(正向|中性|负向)主题[：:\s]*([\u4e00-\u9fff]{2,12})[：:\s]*(\d+)条',text)
              if int(count)<=total]
    p.setdefault('market',{})['sentiment'] = dict(counts,source=site,url=ev['url'],topics=topics,
        sourceId=sid,to=dates[1].isoformat(),**{'from':dates[0].isoformat()})
    return True


def add_batch(p,text,ev,sid):
    batch = re.search(r'批次(?:号)?[：:\s]*([A-Za-z0-9_-]{2,32})',text)
    if not batch:
        return False
    q = p['quality']
    if q.get('batch') and q['batch']!=batch[1]:
        return False
    values = {}
    if '5分制' in text or '满分5分' in text:
        for key,word in [('sweet','感知甜度'),('acid','酸度'),('aroma','香气'),('juice','汁水感')]:
            v = score(text,word,5)
            if v is not None:
                values[key] = v
    brix = re.search(r'(?:实测|折光仪|测得)[^，。；]{0,10}?'+NUMBER+r'\s*°\s*Bx',text,re.I)
    if brix and float(brix[1])<=100:
        values['brix'] = float(brix[1])
    textures = re.findall('细腻化渣|脆爽|软糯|酥脆|细腻|爽脆',text)
    if textures and re.search('品鉴|试吃|口感',text):
        values['textures'] = list(dict.fromkeys(textures))
    if values:
        q.update(**values,batch=batch[1],basis=ev['title'],sourceId=sid)
    return bool(values)


def apply(p,ev,scope,today):
    """A reference can be shown independently even when it cannot update this product."""
    text = ev['text']
    sel = p['selection']
    if not belongs(p,text) or DENY.search(text) or SENSITIVE.search(text):
        return False
    area = sel['area']
    if not any(area.get(k) and area[k] in text for k in ('town','county','village')):
        return False
    counties=full_county(text)
    if counties and counties!={(area['province'],area['county'])}:
        return False
    if area['town'] and area['town'] not in text and re.search('[镇乡村]',text):
        return False
    if re.search('其他果园|另一家|分别|对比|相比|邻村|全市|全省|不含|未核实|并不是|尚无|不属|尚不|预测|未公开|传闻',text):
        return False
    rest=text.replace(p['owner'],'')
    if re.search('果园|合作社|农场|庄园|有限公司',rest):
        return False
    if any(cv in rest and cv!=sel['cultivar'] for row in FRUIT if row['path']==sel['path']
           for cv in row.get('cultivars',[])):
        return False
    batches=set(re.findall(r'批次(?:号)?[：:\s]*([A-Za-z0-9_-]{2,32})',text))
    if len(batches)>1 or batches and p.get('evidenceBatch') and p['evidenceBatch'] not in batches:
        return False
    sid = source_id(ev)
    changed = add_market(p,ev,sid,today)
    if ev['date'][:4] == str(today.year) and not any(y!=str(today.year) for y in re.findall(r'(20\d\d)年',text)):
        changed |= add_season(sel,text,sid,today)
        changed |= add_samples(sel,text,sid,scope)
        changed |= add_batch(p,text,ev,sid)
        term = FACTORS.search(text)
        if term and sel['cultivar'] and re.search('使|有利于|促进|得益于|因此',text) and re.search('风味|糖分|酸甜|香气|品质',text):
            rows = sel.setdefault('terroir',[])
            if not any(t['sourceId']==sid for t in rows):
                rows.append(dict(factor=term[0],detail=text,sourceId=sid))
            changed = True
        coords = re.search(r'WGS\s*84.{0,24}?(?:东经|经度)[：: ]*'+NUMBER+r'.{0,10}?(?:北纬|纬度)[：: ]*'+NUMBER,text,re.I)
        if coords and re.search(r'(?:生产|种植|果园)?基地(?:坐标|定位|位置)?[为：:，\s]*WGS\s*84',text,re.I) and not re.search('中心点|县级|乡镇级|办公|注册地址|示意|附近',text) and 70<=float(coords[1])<=140 and 3<=float(coords[2])<=55:
            area.update(lng=float(coords[1]),lat=float(coords[2]),precision='基地',sourceId=sid)
            changed = True
        shipping = re.search(r'([\u4e00-\u9fff]{2,6}市)(?:含运费)?到货价[为：: ]*'+NUMBER+r'元[/／](?:公斤|kg|千克)',text)
        temp = re.search('冷藏|常温|冷冻',text)
        if (shipping and temp and SPEC.search(text) and batches and 0<float(shipping[2])<=10_000_000
                and 0<=(today-date.fromisoformat(ev['date'])).days<=30):
            p.update(city=shipping[1],cost=float(shipping[2]),temp=temp[0],costSourceId=sid)
            changed = True
    if changed:
        if batches:
            p['evidenceBatch']=next(iter(batches))
        add_source(sel, ev)
    return changed
