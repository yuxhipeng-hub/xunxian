"""Public composition catalogue. Join by exact id + section + original name. Generic foods stay separate."""
from pathlib import Path
from collections import defaultdict,Counter
from datetime import date
from urllib.parse import urlsplit,unquote
import json,os,re
from local_feeds import HOME,clock,save,load,norm
from local_merge import AUDIT,store_csv,NAMES,url_ok,INDEX,D
from local_cards import STATE,group_of,exclusions,CERT

INBOX=HOME/'营养来源'
NUTRITION=HOME/'营养资料.json.gz'
def source_key(url):
    # Certificate IDs are case sensitive. Only the spelling of the percent escapes may vary.
    return unquote(urlsplit(url).query) if CERT.fullmatch(url) else url

def check(r):
    if r.get('goods') not in NAMES or not r.get('name'):return '名称或分区无效'
    if not url_ok(r.get('url','')) or not r.get('title') or not r.get('scope'):return '来源依据不完整'
    if r.get('kind') not in ('品类参考','实测','标准','研究','品种资料','包装标示'):return '缺少来源性质'
    if r.get('date'):
        try:
            if date.fromisoformat(r['date'])>date.fromisoformat(clock()[:10]):return '日期晚于今天'
        except ValueError:return '日期格式异常'
    if r.get('kind')=='品类参考':
        if r.get('id') or not re.match(r'https?://',r['url']):return '品类参考不可与单品绑定'
    elif not r.get('id'):return '缺少编号'
    if not isinstance(r.get('items'),list) or not r['items']:return '无可用指标'
    for pair in r['items']:
        if not isinstance(pair,list) or len(pair)!=2:return '非指标数值对'
        k,v=pair
        if not all(isinstance(t,str) and t.strip() and len(t)<128 and not re.search(r'[<>\x00-\x1f]|https?://|治疗|抗癌|降血压|预防疾病|参照值',t) for t in (k,v)):return '指标不适用'
        if not re.search('[0-9]',v) or not re.search(r'[%％a-zA-Z克千毫升焦卡微度比倍‰]',v):return '缺少含量或单位'
    return ''

def sources(state,pairs,articles):
    blocked=exclusions(articles)
    for file in sorted(INBOX.glob('*.jsonl')):
        for line in file.read_text('utf-8-sig').splitlines():
            if not line.strip():continue
            r=json.loads(line)
            if CERT.fullmatch(r.get('url','')) and (r['name'] in blocked or r['title'].split()[-1] in blocked):continue
            yield r
    for k,entry in state.items():
        doc=entry.get('card')
        if (not doc or k!=doc['cert'] or entry.get('name')!=doc['name'] or k in blocked or doc['name'] in blocked or
                not CERT.fullmatch(doc['url'])):continue
        g=group_of(doc['name'],doc['group'])
        p=pairs.get((g,doc['name']))
        if not p:continue
        for panel in doc.get('nutrition',[]):
            yield dict(panel,id=p['id'],name=p['name'],goods=g,url=doc['url'],
                 title='农产品质量安全中心 · '+doc['name']+' · '+k)

def compile_rows(pp,rows):
    ids={p['id']:p for p in pp}
    product=defaultdict(list);general=defaultdict(list);bad=[];seen=set()
    for raw in rows:
        r={k:raw.get(k,'') for k in ('id','goods','name','url','title','date','scope','kind','items')}
        if isinstance(r['items'],list):
            r['items']=[pair.copy() if isinstance(pair,list) else pair for pair in r['items']]
        for pair in r['items'] if isinstance(r['items'],list) else []:
            if isinstance(pair,list) and len(pair)==2 and isinstance(pair[1],str):
                pair[1]=re.sub('^[<>]',lambda m:'＞' if m[0]=='>' else '＜',pair[1])
        if r['kind']=='实测' and ('未标明取样批次' in r['scope'] or '亚果会' in r['title']):
            r['kind']='品种资料'
        # In this one protection document the two fat values contradict each other.
        # Retain the unaffected cells and make the conflict visible in the audit.
        if (r['id']=='lead-032b27c7ea72f54487c5d5f2' and r['name']=='寿光文蛤' and
            r['kind']=='标准' and r['url'].startswith('https://www.cnipa.gov.cn/') and isinstance(r['items'],list)):
            kept=[pair for pair in r['items'] if pair[0]!='脂肪']
            if len(kept)!=len(r['items']):
                bad.append([r['goods'],r['name'],'同一保护要求中脂肪指标冲突，单项隔离',r['url']])
                if not kept:continue
                r['items']=kept
        if (r['id']=='lead-0069ec5cea7ba6e8eab8a500' and r['name']=='天峻牦牛' and
            r['kind']=='标准' and r['url'].startswith('https://www.cnipa.gov.cn/') and isinstance(r['items'],list)):
            kept=[pair for pair in r['items'] if pair!=['维生素B1','64.15 mg/100g']]
            if len(kept)!=len(r['items']):
                bad.append([r['goods'],r['name'],'维生素B1原文量级待复核，不换算也不推荐',r['url']])
                if not kept:continue
                r['items']=kept
        reason=check(r)
        if not reason and r['kind']!='品类参考':
            p=ids.get(r['id'])
            if not p or (p['goods'],p['name'])!=(r['goods'],r['name']):reason='编号、商品或分区不一致'
            elif p['lead'].get('otherCard') or p['lead'].get('ambiguous'):reason='同名归属待核'
        if reason:
            bad.append([r['goods'],r['name'],reason,r['url']]);continue
        r['items']=[list(t) for t in dict.fromkeys(tuple(a) for a in r['items'])]
        key=(r['id'],r['goods'],r['name'],source_key(r['url']),r['date'],r['kind'],r['scope'],tuple(sorted(map(tuple,r['items']))))
        if key in seen:continue
        seen.add(key)
        if r['kind']=='品类参考':
            if urlsplit(r['url']).hostname=='fdc.nal.usda.gov':
                r['url']='https://fdc.nal.usda.gov/download-datasets/'
            elif urlsplit(r['url']).hostname=='www.mext.go.jp':
                r['url']='https://www.mext.go.jp/a_menu/syokuhinseibun/mext_00001.html'
            general[r['goods']].append(r)
        else:product[r['id']].append(r)
    for group in product.values():
        # Same public card can repeat its lab results in an undated front table.
        # Keep the dated report and any unmatched or conflicting rows, per URL.
        reports={(r['url'],k,v) for r in group if r['kind']=='实测' and r['date'] and
                 CERT.fullmatch(r['url']) and r['scope'].startswith('营养品质鉴定报告') for k,v in r['items']}
        for r in group:
            if r['kind']=='实测' and not r['date'] and r['scope']=='登记表实测值，检测日期未列':
                r['items']=[pair for pair in r['items'] if (r['url'],*pair) not in reports]
        group[:]=[r for r in group if r['items']]
        group.sort(key=lambda r:(r['kind']=='实测',r['date'],len(r['items'])),reverse=True)
    records=[r for values in product.values() for r in values]
    food=[r for values in general.values() for r in values]
    stats=dict(checked=clock(),products=len(product),cells=sum(len(r['items']) for r in records),
               covered=len({r['goods'] for r in records+food}),
               measured=len({r['id'] for r in records if r['kind']=='实测'}),
               standards=len({r['id'] for r in records if r['kind']=='标准'}),
               groups=len(general),referenceCells=sum(len(r['items']) for r in food),
               sections=len({r['goods'] for r in records}),categories=len({D[INDEX[r['goods']]]['path'][0] for r in records}),
               vitaminC=len({r['id'] for r in records if any('维生素C' in k for k,v in r['items'])}),rejected=len(bad))
    return dict(products=product,groups=general,stats=stats),records,food,bad

TRAITS=('taste','appearance','sugar','shipping')
def highlight_rows(pp,products):
    for p in pp:
        if p['lead'].get('otherCard') or p['lead'].get('ambiguous'):continue
        facts=[];urls=[]
        panels=products.get(p['id'],[])
        for k in TRAITS:
            field=p['layers'].get(k,{})
            v=field.get('value','')
            i=field.get('index')
            url=p['evidence'][i].get('url','') if isinstance(i,int) and 0<=i<len(p['evidence']) else ''
            if (not v or not url_ok(url) or len(v)>98 or v in facts or
                re.search('待查|未查到|暂无|待核|保健|疗效|预防|降血|治疗|抗癌|免疫力|治愈',v) or
                (k=='sugar' and any(key in v for r in panels for key,_ in r['items']))):
                facts.append('');continue
            facts.append(v);urls.append(url)
        if not any(facts) and not panels:continue
        values=[]
        for r in panels:
            values.append('【'+' · '.join(filter(None,(r['kind'],r['scope'],r['date'])))+'】'+
                          '，'.join(k+' '+v for k,v in r['items']))
            urls.append(r['url'])
        yield [p['id'],p['category'],p['goods'],p['name'],*facts,'\n'.join(values),'\n'.join(dict.fromkeys(urls))]

def release(c,articles):
    pp=c['discoveries']
    pairs={(p['goods'],p['name']):p for p in pp}
    data,records,food,bad=compile_rows(pp,sources(load(STATE,{}),pairs,articles))
    if not records and not food:return
    def export(name,header,rows):
        path=AUDIT/(name+'.tmp')
        store_csv(path,header,rows)
        try:os.replace(path,AUDIT/(name+'.csv'))
        except PermissionError:os.replace(path,AUDIT/(name+'-最新.csv'))
    for name,collection in [('单品营养依据',records),('品类营养参考',food)]:
        export(name,['商品编号','大类','商品分区','名称','资料类型','营养指标','数值与单位','适用范围','来源日期','来源','网址'],
          ([r['id'],D[INDEX[r['goods']]]['path'][0],r['goods'],r['name'],r['kind'],k,v,r['scope'],r['date'],r['title'],r['url']] for r in collection for k,v in r['items']))
    from local_highlights import publish_features
    publish_features(pp,data,export)
    save(NUTRITION,data)
    export('营养待核',['分区','商品','待核原因','来源'],bad)
    group=defaultdict(set);counts=Counter()
    for r in records:
        group[r['goods']].add(r['id']);counts[r['goods']]+=len(r['items'])
    export('营养覆盖',['大类','小类','分区','有单品资料的档案','单品指标数','品类参考食物'],
           ([*d['path'],len(group[g]),counts[g],'、'.join(row['name'] for row in data['groups'].get(g,[]))] for d in D for g in [d['path'][2]]))
    save(HOME/'营养统计.json',data['stats'])

if __name__=='__main__':
    from local_monitor import exclusive
    from local_feeds import cached_articles
    from local_merge import BASE,UPDATE,amend_projection
    with exclusive() as locked:
        if not locked:raise SystemExit('采集器运行中，下一批自动合并。')
        c=load(BASE)['catalogue']
        amend_projection(c,load(UPDATE))
        release(c,list(cached_articles()))
        print(load(HOME/'营养统计.json'))
