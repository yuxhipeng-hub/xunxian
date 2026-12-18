"""Scoped identity links: explicit aliases and membership, never cross-product measurements."""
from collections import Counter,defaultdict
from types import SimpleNamespace
import re
from harvest import D,SENSITIVE
from harvest_bind import INDEX,clean
from harvest_details import CORE,TITLES
from harvest_publish import convert

def spelling(name):
    def number(m):
        s=m[0];digits='零一二三四五六七八九'
        if '十' in s:
            a,b=s.split('十')
            return str(10*(digits.index(a) if a else 1)+(digits.index(b) if b else 0))
        return str(digits.index(s))
    n=clean(name).replace('桔','橘').replace('沙糖','砂糖')
    return re.sub('(?<![一二三四五六七八九十])(?:[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九])(?=号)',number,n)

def append(obj,key,item):
    items=obj.setdefault(key,[])
    if item not in items:items.append(item)

def associate(c,pack,blocked):
    from local_merge import proof,addfields,url_ok
    pp=c['discoveries']
    names=defaultdict(dict);alternate=defaultdict(dict);series=set()
    byid={p['id']:p for p in pp}
    for p in pp:
        names[p['goods'],spelling(p['name'])][p['id']]=p
    def one(rows):
        if len(rows)==1:
            p=next(iter(rows.values()))
            if not blocked(p):return p
    def exact(g,n):
        return one({i:p for i,p in names[g,spelling(n)].items() if clean(p['name'])==clean(n)})
    def valid(r):
        return (r['goods'] in INDEX and r['name'] and url_ok(r['url']) and r['title'] and
                r['scope'] and not SENSITIVE.search(' '.join((r['scope'],r['url'],r['title']))))
    def index(p,a,r,kind,other=None):
        if not a or a==p['name'] or a==p['goods']:return
        append(p['selection'],'cultivarAliases',a)
        record=dict(alias=a,relation=kind,url=r['url'],title=r['title'],scope=r['scope'])
        if other:record['id']=other['id']
        append(p['lead'],'nameSources',record)
    def alias(r):
        g,n,a=r['goods'],r['name'],r['alias']
        p=exact(g,n)
        if not p or not valid(r) or not a or a==g or a==n:return False
        key=g,spelling(a)
        if r.get('relation')=='系列':
            series.add(key)
            index(p,a,r,'系列')
        else:
            other=exact(g,a)
            relation='异写' if r.get('relation')=='异写' else '别名'
            index(p,a,r,relation,other)
            if other and other!=p:index(other,n,r,relation,p)
            alternate[key][p['id']]=p
        return True
    pending=[r for r in pack['aliases'] if not alias(r)]
    # First create only reviewed identities. Use a second pass to resolve synonyms
    # whose canonical form was itself missing in the old catalogue.
    delay={(a['goods'],spelling(a['alias'])) for a in pending}
    confirmed=set()
    def bind(r,create):
        g,n,parent=r['goods'],r['name'],r['parent']
        if (not valid(r) or n in (parent,g) or n not in r['scope'] or not 2<=len(n)<=40
            or SENSITIVE.search(n+parent) or not re.fullmatch(r'[\w·（）()‐-]+',n)):return
        key=g,spelling(n)
        if key in series:return
        owner=exact(g,parent)
        p=exact(g,n) or one(names[key]) or (one(alternate[key]) if not names[key] else None)
        if not p and (not create or names[key] or alternate[key]):return
        text=parent+'的资料列有“'+n+'”。该商品的检测值和产期仅适用于原商品。'
        fields={'regionalRef':text}
        ev=proof(parent,r,fields)
        if not p:
            record=dict(evidence=ev,name=n,fields={},latest=False,mode='登记品种',channel='登记资料',cycle='本地')
            p=convert(INDEX[g],clean(n),[record],SimpleNamespace(tag='local-monitor'))
            if p['id'] in byid:return
            p['stage']=p['lead']['stage']='登记线索'
            pp.append(p);byid[p['id']]=p;names[key][p['id']]=p
        if p==owner or blocked(p):return
        if spelling(p['name'])==key[1] and p['name']!=n and n not in p['selection'].get('cultivarAliases',[]):
            index(p,n,r,'异写')
        addfields(p,fields,ev,'register')
        row=dict(name=parent,id=owner['id'] if owner else '',raw=n,url=r['url'],title=r['title'],scope=r['scope'])
        append(p['lead'],'registerLinks',row)
        if owner:append(owner['lead'],'varietyChildren',dict(name=p['name'],id=p['id']))
        confirmed.add((g,parent,n))
    records=pack['registered']
    for r in records:
        if (r['goods'],spelling(r['name'])) not in delay:bind(r,True)
    for r in pending:alias(r)
    for r in records:
        if (r['goods'],spelling(r['name'])) in delay:bind(r,True)
    # Later monitor runs can link newly discovered parents to known names. Do not
    # create unreviewed products from arbitrary ingredient or description strings.
    for p in list(pp):
        field=p['layers'].get('registered')
        if not field or blocked(p):continue
        ev=p['evidence'][field['index']]
        for raw in re.split('[、，,；;]',field['value']):
            raw=raw.strip()
            if (p['goods'],p['name'],raw) in confirmed:continue
            bind(dict(goods=p['goods'],parent=p['name'],name=raw,scope=field['value'],
                      title=ev['title'],url=ev['url'],date=ev.get('date','')),False)
    reviewed=set(pack['reviewed'])
    for p in pp:
        before=pack['before'].get(p['id'])
        m=p['lead']
        if before is None and p['id'] in reviewed:
            m['recovered']=True
        if before is not None:
            extra=[k for k in CORE if k in p['layers'] and k not in before and
                   not (k=='maturity' and 'season' in p['layers'])]
            if extra:m['recoveredFields']=extra

def audit(c,pack,csv):
    pp=c['discoveries']
    rows=[];aliases=[];links=[];items=[];groups=defaultdict(list)
    for p in pp:
        g,n,m=p['goods'],p['name'],p['lead']
        groups[g].append(p)
        for r in m.get('nameSources',[]):
            aliases.append([g,n,r['relation'],r['alias'],p['id'],r['scope'],r['title'],r['url']])
        for r in m.get('registerLinks',[]):
            links.append([g,n,p['id'],r['raw'],r['name'],r['id'],r['scope'],r['title'],r['url']])
        if m.get('recovered') or m.get('recoveredFields'):
            cols=[k for k in (m.get('recoveredFields') or CORE) if k in p['layers']]
            items.append([g,n,p['id'],'原档补项' if m.get('recoveredFields') else '补回有详情' if cols else '仅登记关系',
                '、'.join(TITLES[k] for k in cols),'、'.join(p['selection'].get('cultivarAliases',[])),
                '、'.join(dict.fromkeys(r['name'] for r in m.get('registerLinks',[]))),
                ' '.join(dict.fromkeys(p['evidence'][p['layers'][k]['index']]['url'] for k in cols)) or p['ref']])
    for item in D:
        g=item['path'][2];ps=groups[g]
        new=[p for p in ps if p['lead'].get('recovered')]
        rows.append([*item['path'],pack['sections'].get(g,0),sum(p['id'] in pack['before'] for p in ps),
             len(ps),sum(bool(p['lead']['dimensions']) for p in new),sum(not p['lead']['dimensions'] for p in new),
             sum(bool(p['lead'].get('recoveredFields')) for p in ps),
             sum(len(p['selection'].get('cultivarAliases',[])) for p in ps),
             sum(len(p['lead'].get('registerLinks',[])) for p in ps),
             sum(not p['lead']['dimensions'] for p in ps)])
    csv('327分区复核',['大类','中类','商品分区','历史原文关联数','原有档案','当前档案','补回有详情','补回仅登记关系','原档补项','别名和系列关联','登记关联','当前仍缺详情'],rows)
    csv('别名对照',['商品分区','名称','关系','检索名','编号','适用范围','来源','网址'],aliases)
    csv('登记品种关联',['商品分区','品种','编号','原文名称','登记商品','商品编号','原文范围','来源','网址'],links)
    csv('补回品种与卖点',['商品分区','名称','编号','处理方式','新增字段','别名或系列','关联商品','来源网址'],items)
    # Every unlinked item from subsequent harvests remains available for review,
    # including tables which have a mix of known cultivars and unknown raw materials.
    linked={(r[0],r[4],r[3]) for r in links}
    queue=[]
    for p in pp:
        field=p['layers'].get('registered')
        if not field:continue
        ev=p['evidence'][field['index']]
        for name in dict.fromkeys(t.strip() for t in re.split('[、，,；;]',field['value'])):
            if not name or name in (p['goods'],p['name']) or (p['goods'],p['name'],name) in linked:continue
            scope='同一档案的已知别名' if name in p['selection'].get('cultivarAliases',[]) else '待判定品种、原料或描述'
            queue.append([p['goods'],p['name'],name,scope,field['value'],ev['title'],ev['url']])
    csv('登记表未关联项',['分区','商品','未单独关联名称','状态','完整原文','标题','来源'],queue)
